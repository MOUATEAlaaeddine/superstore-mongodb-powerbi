"""Étape 1 - Chargement brut : CSV -> superstore.raw_sales.

- Détecte l'encodage (UTF-8, sinon Windows-1252) et vérifie les 21 en-têtes attendus.
- Toutes les valeurs sont stockées en TEXTE, sans transformation (zone « brute »).
- Réexécutable : chargement dans une collection temporaire puis renommage atomique
  (dropTarget) -> jamais de doublon d'un run à l'autre.
- Chaque exécution est tracée dans superstore.load_runs.
"""
import csv
import hashlib
import io
import sys
from datetime import datetime, timezone

from common import DATA_FILE, get_db

EXPECTED = ["Row ID", "Order ID", "Order Date", "Ship Date", "Ship Mode", "Customer ID",
            "Customer Name", "Segment", "Country", "City", "State", "Postal Code", "Region",
            "Product ID", "Category", "Sub-Category", "Product Name", "Sales", "Quantity",
            "Discount", "Profit"]


def decode(raw: bytes):
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8"), "utf-8-sig"
    try:
        return raw.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return raw.decode("cp1252"), "windows-1252"


def main():
    raw = DATA_FILE.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    text, encoding = decode(raw)
    reader = csv.reader(io.StringIO(text, newline=""))
    header = [h.strip() for h in next(reader)]
    missing = [c for c in EXPECTED if c not in header]
    if missing:
        sys.exit(f"En-têtes manquants : {missing}")

    now = datetime.now(timezone.utc)
    docs, bad_width = [], 0
    for line_no, row in enumerate(reader, start=2):  # ligne 1 = en-tête
        if not any(cell.strip() for cell in row):
            continue
        if len(row) != len(header):
            bad_width += 1
        doc = {h: (row[i] if i < len(row) else None) for i, h in enumerate(header)}
        doc["_id"] = line_no                      # n° de ligne du fichier = identifiant brut stable
        doc["_source"] = {"file": DATA_FILE.name, "line": line_no, "sha256": sha}
        docs.append(doc)

    db = get_db()
    tmp = db["raw_sales_tmp"]
    tmp.drop()
    if docs:
        tmp.insert_many(docs, ordered=True)
    db.client.admin.command("renameCollection", f"{db.name}.raw_sales_tmp",
                            to=f"{db.name}.raw_sales", dropTarget=True)

    run = {"step": "load_raw", "at": now, "file": DATA_FILE.name, "sha256": sha,
           "encoding": encoding, "columns": len(header), "rows_in_file": len(docs),
           "rows_wrong_width": bad_width, "rows_in_raw_sales": db.raw_sales.count_documents({})}
    db.load_runs.insert_one(dict(run))
    run["at"] = now.isoformat()
    print(f"raw_sales chargé : {run['rows_in_raw_sales']} documents "
          f"(encodage {encoding}, {len(header)} colonnes, lignes de largeur anormale : {bad_width})")
    if run["rows_in_raw_sales"] != len(docs):
        sys.exit("ERREUR : nombre de documents différent du nombre de lignes lues")


if __name__ == "__main__":
    main()
