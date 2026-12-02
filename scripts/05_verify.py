"""Étape 5 - Contrôles d'exécution et réconciliation.

Compare, de façon indépendante :
  fichier CSV  <->  raw_sales  <->  sales_clean + sales_rejects  <->  superstore_powerbi.xlsx
  <->  résultats d'agrégation MongoDB (results/analyses.json).
Écrit results/controles.json et results/controles.md ; code retour 1 si un contrôle échoue.
"""
import csv
import io
import json
import sys
from datetime import date, datetime, timezone

import pandas as pd
from openpyxl import load_workbook

from common import DATA_FILE, RESULTS, XLSX_FILE, get_db

TOL = 1e-6
checks = []


def check(name, ok, detail):
    checks.append({"check": name, "ok": bool(ok), "detail": detail})


def main():
    db = get_db()
    # --- fichier source relu indépendamment ---
    raw_bytes = DATA_FILE.read_bytes()
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        text = raw_bytes.decode("cp1252")
    rows = list(csv.DictReader(io.StringIO(text, newline="")))
    csv_sales = sum(float(r["Sales"]) for r in rows)
    csv_profit = sum(float(r["Profit"]) for r in rows)

    raw_n = db.raw_sales.count_documents({})
    clean_n = db.sales_clean.count_documents({})
    rej_n = db.sales_rejects.count_documents({})
    check("CSV -> raw_sales : même nombre de lignes", len(rows) == raw_n, f"CSV {len(rows)} / raw {raw_n}")
    check("raw = clean + rejets", raw_n == clean_n + rej_n, f"{raw_n} = {clean_n} + {rej_n}")
    check("chaque rejet a au moins un motif",
          db.sales_rejects.count_documents({"reasons.0": {"$exists": False}}) == 0, f"{rej_n} rejets")
    check("validateur $jsonSchema actif sur sales_clean",
          "validator" in db.command("listCollections", filter={"name": "sales_clean"})["cursor"]["firstBatch"][0]["options"],
          "validationLevel strict / action error")

    agg = list(db.sales_clean.aggregate([{"$group": {"_id": None, "s": {"$sum": "$sales"}, "p": {"$sum": "$profit"},
                                                      "q": {"$sum": "$quantity"}}}]))[0]
    m_orders = len(db.sales_clean.distinct("order_id"))
    m_customers = len(db.sales_clean.distinct("customer.id"))
    rej_sales = sum(float(d["raw"]["Sales"]) for d in db.sales_rejects.find({}, {"raw.Sales": 1})
                    if d.get("raw") and _isnum(d["raw"].get("Sales")))
    check("CA : CSV = clean + rejets", abs(csv_sales - agg["s"] - rej_sales) < 1e-4,
          f"CSV {csv_sales:.4f} / clean {agg['s']:.4f} / rejets {rej_sales:.4f}")
    if rej_n == 0:
        check("Bénéfice : CSV = clean", abs(csv_profit - agg["p"]) < 1e-4, f"CSV {csv_profit:.4f} / clean {agg['p']:.4f}")

    # --- relecture du classeur Excel ---
    wb = load_workbook(XLSX_FILE)
    ws = wb["Sales"]
    tables = {n for s in wb.worksheets for n in s.tables.keys()}
    check("tableaux Excel Sales, Calendar, Export_Info présents",
          {"Sales", "Calendar", "Export_Info"} <= tables, sorted(tables))
    header = [c.value for c in ws[1]]
    first = [c.value for c in ws[2]]
    types = {h: type(v).__name__ for h, v in zip(header, first)}
    check("types Excel : dates", isinstance(first[header.index("Order Date")], datetime) and
          isinstance(first[header.index("Ship Date")], datetime), types["Order Date"])
    check("types Excel : nombres", all(isinstance(first[header.index(h)], (int, float))
                                     for h in ["Sales", "Profit", "Quantity", "Discount", "Ship Days"]),
          {h: types[h] for h in ["Sales", "Profit", "Quantity", "Discount", "Ship Days"]})
    postal_idx = header.index("Postal Code")
    postal = [r[postal_idx] for r in ws.iter_rows(min_row=2, values_only=True)]
    postal_fmt = ws.cell(row=2, column=postal_idx + 1).number_format
    check("Postal Code : texte à 5 chiffres", all(isinstance(p, str) and len(p) == 5 and p.isdigit() for p in postal)
          and postal_fmt == "@", f"{sum(p.startswith('0') for p in postal)} codes commencent par 0 ; format '{postal_fmt}'")

    df = pd.read_excel(XLSX_FILE, sheet_name="Sales", dtype={"Postal Code": str})
    check("Excel : lignes = sales_clean", len(df) == clean_n, f"{len(df)} / {clean_n}")
    check("Excel : Row ID uniques et identiques à sales_clean",
          df["Row ID"].is_unique and set(df["Row ID"]) == set(db.sales_clean.distinct("row_id")), "")
    for col, ref in [("Sales", agg["s"]), ("Profit", agg["p"]), ("Quantity", agg["q"])]:
        check(f"Excel : somme {col} = MongoDB", abs(df[col].sum() - ref) < TOL, f"{df[col].sum():.4f} / {ref:.4f}")
    check("Excel : commandes distinctes = MongoDB", df["Order ID"].nunique() == m_orders, f"{df['Order ID'].nunique()}")
    check("Excel : clients distincts = MongoDB", df["Customer ID"].nunique() == m_customers, f"{df['Customer ID'].nunique()}")

    cal = pd.read_excel(XLSX_FILE, sheet_name="Calendar")
    contiguous = (cal["Date"].diff().dropna().dt.days == 1).all()
    covers = cal["Date"].min() <= df["Order Date"].min() and cal["Date"].max() >= df["Ship Date"].max()
    check("Calendar : dates continues et couvrant commandes/expéditions", contiguous and covers,
          f"{cal['Date'].min().date()} -> {cal['Date'].max().date()} ({len(cal)} jours)")

    info = dict(pd.read_excel(XLSX_FILE, sheet_name="Export_Info").values.tolist())
    check("Export_Info cohérent", int(info["Rows exported"]) == len(df)
          and abs(float(info["Total Sales"]) - df["Sales"].sum()) < 1e-3, f"{info['Export timestamp (UTC)']}")

    # --- résultats d'agrégation MongoDB vs recalcul pandas sur l'export ---
    a = json.loads((RESULTS / "analyses.json").read_text(encoding="utf-8"))
    k = a["kpi_global"]

    def kpis(d):
        s, p = float(d["Sales"].sum()), float(d["Profit"].sum())
        return {"sales": round(s, 2), "profit": round(p, 2), "margin": round(p / s, 4),
                "orders": int(d["Order ID"].nunique()), "customers": int(d["Customer ID"].nunique()),
                "lines": len(d), "avg_ship_days_line": round(float(d["Ship Days"].mean()), 4)}
    g = kpis(df)
    check("KPI globaux : pipeline MongoDB = recalcul sur l'export",
          all(abs(g[x] - k[x]) < 0.006 for x in g), g)
    y = df["Order Date"].dt.year
    filters = {"Region = West": df["Region"] == "West", "Category = Technology": df["Category"] == "Technology",
               "Year = 2017": y == 2017,
               "Region = West ET Category = Furniture ET Year = 2016":
                   (df["Region"] == "West") & (df["Category"] == "Furniture") & (y == 2016)}
    for s in a["control_slices"]:
        g = kpis(df[filters[s["label"]]])
        check(f"KPI filtrés ({s['label']}) : MongoDB = export", all(abs(g[x] - s[x]) < 0.006 for x in g),
              {x: g[x] for x in ["sales", "profit", "orders", "customers"]})
    yr = {int(k): round(float(v), 2) for k, v in df.groupby(y)["Sales"].sum().items()}
    check("CA annuel : MongoDB = export", all(abs(yr[r["year"]] - r["sales"]) < 0.006 for r in a["yearly"]), yr)

    ok = all(c["ok"] for c in checks)
    out = {"run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "all_ok": ok,
           "passed": sum(c["ok"] for c in checks), "total": len(checks), "checks": checks}
    (RESULTS / "controles.json").write_text(json.dumps(out, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    md = [f"# Contrôles d'exécution ({out['run_at']})", "",
          f"Résultat : **{out['passed']}/{out['total']} contrôles OK**", "", "| Contrôle | OK | Détail |", "|---|---|---|"]
    md += [f"| {c['check']} | {'✅' if c['ok'] else '❌'} | {str(c['detail']).replace('|', '/')} |" for c in checks]
    (RESULTS / "controles.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    for c in checks:
        print(("OK  " if c["ok"] else "KO  ") + c["check"])
    print(f"{out['passed']}/{out['total']} contrôles OK")
    sys.exit(0 if ok else 1)


def _isnum(v):
    try:
        float(v)
        return True
    except (TypeError, ValueError):
        return False


if __name__ == "__main__":
    main()
