"""Test des règles de nettoyage par injection d'anomalies.

Le jeu réel ne contient aucune ligne invalide : on construit un petit CSV de test
(lignes réelles + anomalies volontaires) et on l'exécute dans une base SÉPARÉE
`superstore_test`, supprimée à la fin. La base `superstore` n'est pas touchée.
"""
import csv
import io
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
TEST_DB = "superstore_test"


def main():
    src = (ROOT / "data" / "Sample - Superstore.csv").read_bytes().decode("cp1252")
    rows = list(csv.reader(io.StringIO(src, newline="")))
    header, base = rows[0], rows[1:6]
    H = {h: i for i, h in enumerate(header)}

    def variant(row_id, **changes):
        r = list(base[0]); r[H["Row ID"]] = str(row_id)
        for k, v in changes.items():
            r[H[k.replace("_", " ").replace("Sub Category", "Sub-Category")]] = v
        return r
    cases = {  # row_id : (ligne, motif attendu ou None si la ligne doit être gardée)
        101: (variant(101, Order_Date="2/30/2016"), "order_date_invalide"),
        102: (variant(102, Order_Date="3/10/2016", Ship_Date="3/5/2016"), "ship_date_avant_order_date"),
        103: (variant(103, Sales="-5"), "sales_non_positif"),
        104: (variant(104, Discount="1.5"), "discount_hors_0_1"),
        105: (variant(105, Quantity="abc"), "quantity_invalide"),
        106: (variant(106, Customer_ID=""), "customer_id_manquant"),
        107: (variant(107, Postal_Code="ABC12"), "postal_code_invalide"),
        108: (variant(108, Profit="n/a"), "profit_non_numerique"),
        109: (variant(109, Order_Date="13/01/2016"), "order_date_invalide"),
        110: (variant(110, Postal_Code="1752"), None),          # doit devenir "01752"
        111: (variant(111, Profit="-50.5"), None),              # perte conservée
        112: (variant(112, Postal_Code=""), None),              # code postal manquant -> null, gardé
        113: (variant(113, Customer_Name="  Claire Gute  "), None),  # espaces supprimés
    }
    dup_row_id = list(base[1])                                  # Row ID déjà utilisé (2)
    exact_dup = list(base[2]); exact_dup[H["Row ID"]] = "120"   # doublon exact de la ligne 3

    tmp = Path(tempfile.mkdtemp(prefix="superstore_test_"))
    csv_path = tmp / "test.csv"
    with open(csv_path, "w", newline="", encoding="cp1252") as f:
        w = csv.writer(f)
        w.writerow(header); w.writerows(base); w.writerows(r for r, _ in cases.values())
        w.writerow(dup_row_id); w.writerow(exact_dup)

    env = dict(os.environ, SUPERSTORE_DB=TEST_DB, SUPERSTORE_CSV=str(csv_path))
    env.setdefault("MONGODB_URI", "mongodb://127.0.0.1:27017")
    py = sys.executable
    subprocess.run([py, str(ROOT / "scripts" / "01_load_raw.py")], env=env, check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["mongosh", env["MONGODB_URI"], "--quiet", "--file", str(ROOT / "pipelines" / "02_clean.js")],
                   env=env, check=True, stdout=subprocess.DEVNULL)

    from pymongo import MongoClient
    db = MongoClient(env["MONGODB_URI"])[TEST_DB]
    failures = []
    rejects = {d["raw"]["Row ID"]: d["reasons"] for d in db.sales_rejects.find()}
    for rid, (_, expected) in cases.items():
        if expected:
            if expected not in rejects.get(str(rid), []):
                failures.append(f"Row {rid}: motif attendu {expected}, obtenu {rejects.get(str(rid))}")
        elif db.sales_clean.count_documents({"_id": rid}) != 1:
            failures.append(f"Row {rid}: devait être conservée")
    if "row_id_duplique" not in rejects.get("2", []):
        failures.append(f"Row ID 2 en double : non rejeté ({rejects.get('2')})")
    if db.sales_clean.find_one({"_id": 110})["location"]["postal_code"] != "01752":
        failures.append("code postal 1752 non complété en 01752")
    if db.sales_clean.find_one({"_id": 111})["profit"] != -50.5:
        failures.append("bénéfice négatif modifié")
    if db.sales_clean.find_one({"_id": 112})["location"]["postal_code"] is not None:
        failures.append("code postal vide non converti en null")
    if db.sales_clean.find_one({"_id": 113})["customer"]["name"] != "Claire Gute":
        failures.append("espaces non supprimés")
    if db.sales_clean.find_one({"_id": 120})["quality"]["exact_duplicate_group_size"] != 2:
        failures.append("doublon exact non signalé")
    total = len(base) + len(cases) + 2
    raw, clean, rej = db.raw_sales.count_documents({}), db.sales_clean.count_documents({}), db.sales_rejects.count_documents({})
    if not (raw == total == clean + rej):
        failures.append(f"réconciliation : raw {raw}, clean {clean}, rejets {rej}, attendu {total}")
    try:   # le validateur doit refuser un document invalide inséré directement
        db.sales_clean.insert_one({"_id": 999, "row_id": 999})
        failures.append("le validateur $jsonSchema a accepté un document invalide")
    except Exception:
        pass
    print(f"brut {raw} = propres {clean} + rejets {rej}")
    for rid, reasons in sorted(rejects.items(), key=lambda x: int(x[0])):
        print(f"  rejet Row ID {rid}: {', '.join(reasons)}")
    db.client.drop_database(TEST_DB)
    if failures:
        print("ÉCHECS :\n  " + "\n  ".join(failures)); sys.exit(1)
    print("test_rules : OK (toutes les règles vérifiées ; base de test supprimée)")


if __name__ == "__main__":
    main()
