"""Étape 4 - Export Excel pour Power BI Web, généré depuis MongoDB (sales_clean).

superstore_powerbi.xlsx contient :
  - feuille/tableau « Sales »       : 1 ligne = 1 ligne de commande (grain de sales_clean)
  - feuille/tableau « Calendar »    : table de dates continue (pour YTD, année précédente, YoY)
  - feuille/tableau « Export_Info » : traçabilité (collection source, date d'export, lignes, totaux)
results/controles_mongodb.xlsx contient les résultats agrégés MongoDB servant aux contrôles.

Types : dates = vraies dates Excel, montants = nombres, Postal Code = TEXTE (zéros initiaux gardés).
"""
import json
from datetime import date, datetime, timedelta, timezone

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

from common import RESULTS, XLSX_FILE, get_db

MONTHS_FR = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
DAYS_FR = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]

# (en-tête Excel, chemin dans le document MongoDB, format Excel)
COLUMNS = [
    ("Row ID", "row_id", "0"), ("Order ID", "order_id", None),
    ("Order Date", "order_date", "yyyy-mm-dd"), ("Ship Date", "ship_date", "yyyy-mm-dd"),
    ("Ship Days", "ship_days", "0"), ("Ship Mode", "ship_mode", None),
    ("Customer ID", "customer.id", None), ("Customer Name", "customer.name", None),
    ("Segment", "customer.segment", None), ("Country", "location.country", None),
    ("Region", "location.region", None), ("State", "location.state", None),
    ("City", "location.city", None), ("Postal Code", "location.postal_code", "@"),
    ("Product ID", "product.id", None), ("Product Name", "product.name", None),
    ("Product Name Canonical", "product.name_canonical", None),
    ("Category", "product.category", None), ("Sub-Category", "product.sub_category", None),
    ("Sales", "sales", "#,##0.0000"), ("Quantity", "quantity", "0"),
    ("Discount", "discount", "0.00"), ("Profit", "profit", "#,##0.0000"),
    ("Discount Band", "discount_band", None), ("Discount Band Order", "discount_band_order", "0"),
    ("Order Year", None, "0"), ("Order Month", None, "yyyy-mm"),
    ("Duplicate Group Size", "quality.exact_duplicate_group_size", "0"),
]


def get(doc, path):
    for part in path.split("."):
        doc = doc.get(part) if isinstance(doc, dict) else None
    return doc


def add_table(ws, name, headers, rows, formats=None, style="TableStyleMedium2"):
    ws.append(headers)
    for c in ws[1]:
        c.font = Font(bold=True)
    for r in rows:
        ws.append(r)
    if formats:
        for j, f in enumerate(formats, start=1):
            if f:
                for (cell,) in ws.iter_rows(min_row=2, max_row=len(rows) + 1, min_col=j, max_col=j):
                    cell.number_format = f
    ref = f"A1:{get_column_letter(len(headers))}{len(rows) + 1}"
    t = Table(displayName=name, ref=ref)
    t.tableStyleInfo = TableStyleInfo(name=style, showRowStripes=True)
    ws.add_table(t)
    for j, h in enumerate(headers, start=1):
        ws.column_dimensions[get_column_letter(j)].width = max(10, min(40, len(h) + 4))
    ws.freeze_panes = "A2"


def main():
    db = get_db()
    exported_at = datetime.now(timezone.utc).replace(microsecond=0)
    docs = list(db.sales_clean.find({}, sort=[("row_id", 1)]))
    rows, tot_sales, tot_profit, tot_qty = [], 0.0, 0.0, 0
    for d in docs:
        od = d["order_date"].date()
        row = []
        for header, path, _ in COLUMNS:
            if header == "Order Year":
                v = od.year
            elif header == "Order Month":
                v = date(od.year, od.month, 1)
            else:
                v = get(d, path)
                if isinstance(v, datetime):
                    v = v.date()
            row.append(v)
        rows.append(row)
        tot_sales += d["sales"]; tot_profit += d["profit"]; tot_qty += d["quantity"]

    wb = Workbook()
    ws = wb.active
    ws.title = "Sales"
    add_table(ws, "Sales", [c[0] for c in COLUMNS], rows, [c[2] for c in COLUMNS])

    # Table calendrier continue (libellés « 2016-01 » et « 01 janv. » triés correctement même sans « Trier par colonne »)
    # Table calendrier continue : années complètes couvrant commandes et expéditions
    first = min(d["order_date"] for d in docs).date().replace(month=1, day=1)
    last = max(d["ship_date"] for d in docs).date().replace(month=12, day=31)
    cal, cur = [], first
    while cur <= last:
        cal.append([cur, cur.year, cur.month, f"T{(cur.month - 1) // 3 + 1}", MONTHS_FR[cur.month - 1],
                    date(cur.year, cur.month, 1), f"{cur.year}-{cur.month:02d}", f"{cur.month:02d} {MONTHS_FR[cur.month - 1]}",
                    cur.isoweekday(), DAYS_FR[cur.weekday()]])
        cur += timedelta(days=1)
    wc = wb.create_sheet("Calendar")
    add_table(wc, "Calendar", ["Date", "Year", "Month Number", "Quarter", "Month Name", "Month Start",
                               "Year-Month", "Month Label", "Weekday Number", "Weekday Name"], cal,
              ["yyyy-mm-dd", "0", "0", None, None, "yyyy-mm", None, None, "0", None], style="TableStyleMedium4")

    orders = len(db.sales_clean.distinct("order_id"))
    customers = len(db.sales_clean.distinct("customer.id"))
    info = [["Source collection", f"{db.name}.sales_clean"],
            ["Export timestamp (UTC)", exported_at.strftime("%Y-%m-%d %H:%M:%S")],
            ["Rows exported", len(rows)], ["Total Sales", round(tot_sales, 4)],
            ["Total Profit", round(tot_profit, 4)], ["Total Quantity", tot_qty],
            ["Distinct Orders", orders], ["Distinct Customers", customers],
            ["First Order Date", min(r[2] for r in rows).isoformat()],
            ["Last Order Date", max(r[2] for r in rows).isoformat()],
            ["Raw rows (raw_sales)", db.raw_sales.count_documents({})],
            ["Rejected rows (sales_rejects)", db.sales_rejects.count_documents({})]]
    wi = wb.create_sheet("Export_Info")
    add_table(wi, "Export_Info", ["Item", "Value"], [[k, str(v)] for k, v in info], style="TableStyleLight9")
    wi.column_dimensions["A"].width = 32; wi.column_dimensions["B"].width = 34
    XLSX_FILE.parent.mkdir(parents=True, exist_ok=True)
    wb.save(XLSX_FILE)

    # ----- classeur de contrôle (résultats MongoDB) -----
    a = json.loads((RESULTS / "analyses.json").read_text(encoding="utf-8"))
    wb2 = Workbook()
    w = wb2.active; w.title = "KPI"
    kpi_cols = ["sales", "profit", "margin", "orders", "customers", "lines", "quantity",
                "avg_order_value", "avg_ship_days_line"]
    kpi_rows = [["Global (sans filtre)"] + [a["kpi_global"][k] for k in kpi_cols]]
    kpi_rows += [[s["label"]] + [s[k] for k in kpi_cols] for s in a["control_slices"]]
    add_table(w, "Ctrl_KPI", ["Périmètre"] + kpi_cols, kpi_rows,
              [None, "#,##0.00", "#,##0.00", "0.00%", "0", "0", "0", "0", "#,##0.00", "0.0000"])

    def sheet(name, key, cols, fmts=None):
        ws_ = wb2.create_sheet(name)
        data = a[key]
        add_table(ws_, "Ctrl_" + name, cols, [[r.get(c) for c in cols] for r in data], fmts)
    money = "#,##0.00"
    sheet("Annee", "yearly", ["year", "sales", "profit", "margin", "orders", "customers", "sales_growth", "profit_growth"],
          ["0", money, money, "0.00%", "0", "0", "0.00%", "0.00%"])
    sheet("Mois", "monthly", ["month", "sales", "profit", "orders", "ytd_sales", "cumulative_sales"],
          [None, money, money, "0", money, money])
    sheet("Categorie", "by_category", ["category", "sales", "profit", "margin", "lines"], [None, money, money, "0.00%", "0"])
    sheet("SousCategorie", "by_sub_category", ["category", "sub_category", "sales", "profit", "margin", "status"],
          [None, None, money, money, "0.00%", None])
    sheet("Region", "by_region", ["region", "sales", "profit", "margin", "orders"], [None, money, money, "0.00%", "0"])
    sheet("Etat", "by_state", ["state", "region", "sales", "profit", "margin"], [None, None, money, money, "0.00%"])
    sheet("Segment", "by_segment", ["segment", "sales", "profit", "margin", "orders", "customers", "avg_order_value"],
          [None, money, money, "0.00%", "0", "0", money])
    sheet("Remise", "by_discount_band", ["discount_band", "lines", "sales", "profit", "margin", "share_loss_lines"],
          [None, "0", money, money, "0.00%", "0.00%"])
    sheet("Expedition", "by_ship_mode", ["ship_mode", "lines", "orders", "avg_ship_days_line", "avg_ship_days_order"],
          [None, "0", "0", "0.0000", "0.0000"])
    for key, nm in [("top_products_sales", "TopProduitsCA"), ("worst_products_profit", "PiresProduits"),
                    ("top_customers_sales", "TopClients")]:
        ws_ = wb2.create_sheet(nm)
        add_table(ws_, "Ctrl_" + nm, ["rank", "key", "name", "sales", "profit"],
                  [[r["rank"], r["key"], r["name"], r["sales"], r["profit"]] for r in a[key]],
                  ["0", None, None, money, money])
    wb2.save(RESULTS / "controles_mongodb.xlsx")

    db.load_runs.insert_one({"step": "export_excel", "at": exported_at, "file": XLSX_FILE.name,
                             "rows": len(rows), "sales": tot_sales, "profit": tot_profit})
    print(f"{XLSX_FILE.name} : {len(rows)} lignes, CA {tot_sales:,.2f}, bénéfice {tot_profit:,.2f}, "
          f"{orders} commandes, {customers} clients ; calendrier {len(cal)} jours")


if __name__ == "__main__":
    main()
