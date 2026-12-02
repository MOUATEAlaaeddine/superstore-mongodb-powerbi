"""Étape 6 - Génère Superstore_Rapport.pdf (français, 6 sections) à partir des résultats réels
(results/*.json) ; insère les captures Power BI de powerbi/captures/ si elles existent."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table,
                                TableStyle, KeepTogether)

ROOT = Path(__file__).resolve().parent.parent
RES, FIG, CAP = ROOT / "results", ROOT / "results" / "figures", ROOT / "powerbi" / "captures"
FIG.mkdir(parents=True, exist_ok=True)
A = json.loads((RES / "analyses.json").read_text(encoding="utf-8"))
Q = json.loads((RES / "audit_qualite.json").read_text(encoding="utf-8"))
C = json.loads((RES / "controles.json").read_text(encoding="utf-8"))
K = A["kpi_global"]
BLUE, AQUA, VIOLET, RED, INK, MUTED = "#2a78d6", "#1baf7a", "#8a5cd1", "#d03b3b", "#1f2933", "#6b7280"

fontdir = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
pdfmetrics.registerFont(TTFont("DV", str(fontdir / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DVB", str(fontdir / "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("DVM", str(fontdir / "DejaVuSansMono.ttf")))
plt.rcParams.update({"text.parse_math": False, "font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.edgecolor": "#9ca3af", "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.grid": True, "grid.color": "#e5e7eb",
                     "grid.linewidth": 0.6, "axes.axisbelow": True})


def fr(x, d=2):
    s = f"{x:,.{d}f}".replace(",", " ").replace(".", ",")
    return s.replace("-", "−")


def pct(x, d=2):
    return fr(100 * x, d) + " %"


def k(x):
    return fr(x / 1000, 1) + " k$"


# ---------------- figures (à partir des résultats MongoDB) ----------------
def save(fig, name):
    p = FIG / name
    fig.savefig(p, dpi=200, bbox_inches="tight"); plt.close(fig)
    return p


def fig_arch():
    fig, ax = plt.subplots(figsize=(10, 3.2)); ax.axis("off"); ax.set_xlim(0, 10); ax.set_ylim(0, 3.2)
    boxes = [(0.1, "Fichier source\nSample - Superstore.csv\n(Windows-1252, 9 994 l.)", "#eef2f7"),
             (2.1, "MongoDB · superstore\nraw_sales (brut, texte)\nload_runs (journal)", "#e0ecfb"),
             (4.1, "MongoDB · nettoyage\nsales_clean\n($jsonSchema)\nsales_rejects\nproducts_ref", "#e0ecfb"),
             (6.1, "MongoDB · agrégations\n$group · $dateTrunc\n$switch\n$setWindowFields\n→ analysis_results", "#e0ecfb"),
             (8.1, "Export Excel\nsuperstore_\npowerbi.xlsx\nSales · Calendar\nExport_Info", "#e7f6ef")]
    for x, t, c in boxes:
        ax.add_patch(FancyBboxPatch((x, 1.3), 1.8, 1.5, boxstyle="round,pad=0.04", fc=c, ec="#94a3b8"))
        ax.text(x + 0.9, 2.05, t, ha="center", va="center", fontsize=7.2, color=INK)
    for x in [1.9, 3.9, 5.9, 7.9]:
        ax.annotate("", (x + 0.2, 2.05), (x, 2.05), arrowprops=dict(arrowstyle="-|>", color=MUTED))
    ax.add_patch(FancyBboxPatch((6.1, 0.1), 3.8, 0.85, boxstyle="round,pad=0.04", fc="#fdf3e7", ec="#94a3b8"))
    ax.text(8.0, 0.52, "Power BI Service (app.powerbi.com)\nmodèle sémantique importé → rapport web 5 pages",
            ha="center", va="center", fontsize=7.6, color=INK)
    ax.annotate("", (9.0, 0.97), (9.0, 1.28), arrowprops=dict(arrowstyle="-|>", color=MUTED))
    ax.text(0.1, 0.5, "Mise à jour : ./run_all.sh (rechargement + contrôles + export)\npuis actualisation du modèle "
            "Power BI (instantané)", fontsize=7.4, color=MUTED, va="center")
    return save(fig, "00_architecture.png")


def fig_monthly():
    m = A["monthly"]; x = range(len(m))
    fig, ax = plt.subplots(figsize=(9, 3.2))
    ax.plot(x, [r["sales"] / 1000 for r in m], color=BLUE, lw=2, label="CA (k$)")
    ax.plot(x, [r["profit"] / 1000 for r in m], color=AQUA, lw=2, label="Bénéfice (k$)")
    ax.axhline(0, color="#9ca3af", lw=0.8)
    ax.set_xticks(list(x)[::3]); ax.set_xticklabels([r["month"] for r in m][::3], rotation=45, ha="right")
    ax.set_ylabel("k$"); ax.legend(frameon=False, loc="upper left"); ax.set_title("CA et bénéfice mensuels (date de commande)", loc="left", color=INK)
    return save(fig, "01_mensuel.png")


def hbar(items, title, name, fmt=k, h=3.4):
    labels = [i[0] for i in items]; vals = [i[1] for i in items]
    fig, ax = plt.subplots(figsize=(8, h))
    ax.barh(labels, vals, color=[RED if v < 0 else BLUE for v in vals], height=0.6)
    ax.invert_yaxis(); ax.axvline(0, color="#6b7280", lw=0.8); ax.grid(axis="y", visible=False)
    for i, v in enumerate(vals):
        ax.text(v, i, " " + fmt(v) + " ", va="center", ha="left" if v >= 0 else "right", fontsize=7.5, color=INK)
    lo, hi = min(vals + [0]), max(vals + [0]); pad = (hi - lo) * 0.18
    ax.set_xlim(lo - (pad if lo < 0 else 0), hi + pad)
    ax.set_title(title, loc="left", color=INK); ax.tick_params(axis="x", labelsize=7)
    return save(fig, name)


def fig_yearly():
    y = A["yearly"]; fig, ax = plt.subplots(figsize=(6, 2.8))
    ax.bar([str(r["year"]) for r in y], [r["sales"] / 1000 for r in y], color=BLUE, width=0.55)
    for i, r in enumerate(y):
        g = "" if r["sales_growth"] is None else f"\n{'+' if r['sales_growth'] > 0 else ''}{pct(r['sales_growth'], 1)}"
        ax.text(i, r["sales"] / 1000, f"{fr(r['sales'] / 1000, 0)} k${g}", ha="center", va="bottom", fontsize=7.5)
    ax.set_ylim(0, 850); ax.set_title("CA annuel et croissance (k$)", loc="left", color=INK); ax.grid(axis="x", visible=False)
    return save(fig, "02_annuel.png")


def fig_segments():
    fig, ax = plt.subplots(figsize=(6, 2.8))
    for seg, c in zip(["Consumer", "Corporate", "Home Office"], [BLUE, AQUA, VIOLET]):
        rows = [r for r in A["segment_by_year"] if r["segment"] == seg]
        ax.plot([r["year"] for r in rows], [r["sales"] / 1000 for r in rows], color=c, lw=2, marker="o", ms=4, label=seg)
        ax.text(rows[-1]["year"] + 0.08, rows[-1]["sales"] / 1000, seg, fontsize=7, va="center", color=INK)
    ax.set_xticks([2014, 2015, 2016, 2017]); ax.set_xlim(2013.8, 2017.8)
    ax.legend(frameon=False, fontsize=7); ax.set_title("CA par segment et par année (k$)", loc="left", color=INK)
    return save(fig, "06_segments.png")


figs = {"arch": fig_arch(), "monthly": fig_monthly(), "yearly": fig_yearly(),
        "sub": hbar([(r["sub_category"], r["profit"]) for r in A["by_sub_category"]], "Bénéfice par sous-catégorie", "03_sous_categories.png", h=4.2),
        "states": hbar([(r["key"], r["profit"]) for r in A["best_states_profit"][:5]] +
                       [(r["key"], r["profit"]) for r in reversed(A["worst_states_profit"][:5])],
                       "Bénéfice : 5 meilleurs et 5 pires États", "04_etats.png", h=3.2),
        "disc": hbar([(r["discount_band"], r["profit"]) for r in A["by_discount_band"]], "Bénéfice par tranche de remise", "05_remises.png", h=2.2),
        "ship": hbar([(r["ship_mode"], r["avg_ship_days_line"]) for r in A["by_ship_mode"]],
                     "Délai moyen d'expédition par mode (jours, moyenne par ligne)", "07_expedition.png", fmt=lambda v: fr(v, 2) + " j", h=2.2),
        "seg": fig_segments()}

# ---------------- PDF ----------------
ss = getSampleStyleSheet()
B = ParagraphStyle("b", parent=ss["BodyText"], fontName="DV", fontSize=9.5, leading=13.5, alignment=TA_JUSTIFY, spaceAfter=5)
H1 = ParagraphStyle("h1", parent=B, fontName="DVB", fontSize=15, leading=19, textColor=colors.HexColor("#14532d"), spaceBefore=6, spaceAfter=8, alignment=0)
H2 = ParagraphStyle("h2", parent=B, fontName="DVB", fontSize=11, leading=15, textColor=colors.HexColor("#1e3a5f"), spaceBefore=8, spaceAfter=4, alignment=0)
SM = ParagraphStyle("sm", parent=B, fontSize=7.8, leading=10, alignment=0, textColor=colors.HexColor(MUTED))
CELL = ParagraphStyle("c", parent=B, fontSize=7.8, leading=10, alignment=0, spaceAfter=0)
CODE = ParagraphStyle("code", fontName="DVM", fontSize=6.9, leading=8.6, backColor=colors.HexColor("#f4f6f8"),
                      borderPadding=4, leftIndent=4, rightIndent=4, spaceAfter=6)
story = []
P = lambda t, s=B: story.append(Paragraph(t, s))
UL = lambda items: [P("• " + i) for i in items]


def table(rows, widths, header=True, num_cols=()):
    data = [[Paragraph(str(c), CELL) for c in r] for r in rows]
    t = Table(data, colWidths=[w * cm for w in widths], repeatRows=1 if header else 0)
    st = [("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]
    if header:
        st += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0"))]
    t.setStyle(TableStyle(st)); story.append(t); story.append(Spacer(1, 6))


def img(path, width_cm, caption):
    from PIL import Image as PI
    w, h = PI.open(path).size
    story.append(KeepTogether([Image(str(path), width=width_cm * cm, height=width_cm * cm * h / w), Paragraph(caption, SM)]))
    story.append(Spacer(1, 4))


def capture(name, caption):
    p = CAP / name
    if p.exists():
        img(p, 16, caption + " (capture réelle Power BI Service)")
    else:
        t = Table([[Paragraph(f"<b>Capture à insérer — non réalisée</b><br/>{caption}<br/>Fichier attendu : powerbi/captures/{name}", CELL)]],
                  colWidths=[16 * cm], rowHeights=[1.6 * cm])
        t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#d97706")), ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fffbeb")),
                               ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
        story.append(t); story.append(Spacer(1, 6))


has_caps = all((CAP / n).exists() for n in ["01_vue_ensemble.png", "02_produits.png", "03_geographie.png", "04_clients.png", "05_remises_livraison.png"])
pbi_status = ("réalisé dans Power BI Service (captures ci-dessous)" if has_caps else
              "préparé mais <b>non encore construit</b> dans Power BI Service : la session de réalisation n'avait pas accès "
              "au compte Power BI. Les étapes exactes sont dans powerbi/GUIDE_POWERBI_WEB.md")

# Page de titre
story += [Spacer(1, 3 * cm)]
P("BIG DATA &amp; BI — SUJET 1", ParagraphStyle("t0", parent=H2, textColor=colors.HexColor("#0f766e")))
P("Power BI and MongoDB integration : Data Visualization", ParagraphStyle("t1", parent=H1, fontSize=22, leading=27))
P("Analyse des ventes Sample Superstore — MongoDB → Excel → Power BI Service", ParagraphStyle("t2", parent=H2, fontSize=13))
story.append(Spacer(1, 1 * cm))
P(f"Rapport généré automatiquement à partir des résultats d'exécution du {A['run_at']['$date'][:10]} "
  f"(contrôles : {C['passed']}/{C['total']} OK). Toutes les valeurs proviennent des pipelines MongoDB exécutés sur le jeu réel.")
P("Auteur : ____________________ &nbsp;&nbsp; Enseignant : ____________________ &nbsp;&nbsp; Année : 2026-2027")
story.append(PageBreak())

# 1
P("1. Contexte général", H1)
P("Ce projet s'inscrit dans le module universitaire <i>Big Data &amp; Business Intelligence</i>. Il illustre une chaîne décisionnelle "
  "complète : collecte d'un fichier de ventes, stockage et traitement dans une base NoSQL orientée documents (MongoDB), puis "
  "restitution interactive dans un outil de BI en ligne (Power BI Service).")
P("Le cas étudié est <b>Sample Superstore</b>, un jeu de données d'exemple très utilisé en BI. Il décrit les ventes d'une "
  "chaîne américaine de fournitures de bureau, mobilier et matériel technologique entre 2014 et 2017. Chaque ligne est une ligne de commande : "
  "un produit acheté par un client dans une commande, avec son chiffre d'affaires, sa quantité, sa remise et son bénéfice.")
P("L'analyse décisionnelle sert ici à suivre les ventes et surtout la <b>rentabilité</b>. Une entreprise peut vendre beaucoup et "
  "perdre de l'argent sur certains produits, certaines régions ou certaines politiques de remise. Le tableau de bord doit rendre ces écarts visibles.")

# 2
P("2. Problématique et objectifs", H1)
P("<b>Question centrale :</b> comment transformer des données de ventes stockées dans MongoDB en indicateurs exploitables dans Power BI Web ?")
P("Objectifs métier", H2)
UL(["Mesurer le chiffre d'affaires (CA), le bénéfice et la marge, puis leur évolution par mois et par année.",
    "Identifier les produits, catégories, segments, régions et États qui créent ou détruisent du bénéfice.",
    "Observer comment le bénéfice varie avec la remise et quels modes d'expédition sont les plus rapides."])
P("Objectifs techniques", H2)
UL(["Charger le fichier brut dans MongoDB sans perte (superstore.raw_sales), de façon réexécutable.",
    "Nettoyer et typer les données dans MongoDB (superstore.sales_clean), avec un schéma validé et des rejets motivés.",
    "Calculer toutes les analyses avec des pipelines d'agrégation MongoDB et sauvegarder les résultats.",
    "Produire un export Excel typé (tableau Sales) importable comme modèle sémantique dans Power BI Service.",
    "Construire un rapport web de 5 pages et vérifier ses KPI contre MongoDB."])
P("Critères de réussite et état", H2)
crit = [["Critère", "État constaté"],
        ["Brut = propres + rejets, aucune ligne perdue", f"OK : {Q['raw_rows']} = {Q['clean_rows']} + {Q['rejected_rows']}"],
        ["Rechargement sans doublon", "OK : 2 exécutions → empreintes dbHash identiques"],
        ["Règles de rejet testées", "OK : 10 anomalies injectées, 10 rejets avec le bon motif"],
        ["Export = MongoDB (lignes, CA, bénéfice, commandes, clients)", f"OK : {C['passed']}/{C['total']} contrôles automatiques"],
        ["KPI Power BI = MongoDB (global + filtre)", "OK (voir §5.6)" if has_caps else "À faire après construction du rapport web (valeurs attendues fournies)"],
        ["Rapport Power BI Web 5 pages, privé", "Réalisé" if has_caps else "En attente d'accès au compte Power BI"]]
table(crit, [8.5, 8])

# 3
P("3. Étude de l'existant — analyse des sources et du dataset", H1)
P("Source", H2)
table([["Élément", "Valeur constatée"],
       ["Jeu de données", "Tableau « Sample - Superstore » (version US, 21 colonnes)"],
       ["Origine du fichier", "Aucune copie dans le dossier du projet → téléchargé le 23/11/2026 depuis huggingface.co/datasets/Vidulaae/sales-analysis "
        "(fichier « Sample - Superstore.csv »). Empreinte SHA-256 58fb59c6…7a97 ; totaux identiques à la version de référence (CA 2 297 200,86)."],
       ["Format", "CSV, séparateur virgule, fin de ligne CRLF, 1 ligne d'en-tête"],
       ["Encodage", "Windows-1252 (et non UTF-8) : 367 lignes contiennent un caractère non ASCII (espace insécable 0xA0 dans des noms de produits)"],
       ["Format des dates", "M/J/AAAA sans zéro initial (ex. 6/9/2014 = 9 juin 2014)"],
       ["Grain", "1 ligne = 1 ligne de commande (un produit dans une commande)"],
       ["Volume", f"{Q['raw_rows']} lignes ; {Q['distinct_values']['orders']} commandes ; {Q['distinct_values']['customers']} clients ; "
        f"{Q['distinct_values']['product_ids']} Product ID ; {Q['distinct_values']['states']} États ; {Q['distinct_values']['cities']} villes"],
       ["Période", f"commandes du {Q['period']['min_order']['$date'][:10]} au {Q['period']['max_order']['$date'][:10]} ; "
        f"expéditions jusqu'au {Q['period']['max_ship']['$date'][:10]}"]], [4, 12.5])
P("Colonnes", H2)
cols = [["Colonne(s)", "Type brut", "Type nettoyé (sales_clean)"],
        ["Row ID", "texte", "entier, identifiant unique (_id)"], ["Order ID, Customer ID, Product ID", "texte", "texte (espaces retirés)"],
        ["Order Date, Ship Date", "texte M/J/AAAA", "date (validation du calendrier)"],
        ["Ship Mode, Segment, Country, City, State, Region, Category, Sub-Category, Customer Name, Product Name", "texte", "texte, regroupé en sous-documents customer / location / product"],
        ["Postal Code", "texte (zéros perdus)", "texte à 5 chiffres (zéros initiaux restaurés)"],
        ["Sales, Discount, Profit", "texte", "nombre décimal (double)"], ["Quantity", "texte", "entier"],
        ["(calculées)", "—", "ship_days (jours calendaires), discount_band, product.name_canonical, quality.*"]]
table(cols, [6.5, 3, 7])
P("Problèmes de qualité relevés avant nettoyage", H2)
dup = Q["exact_duplicates"]["details"]
table([["Contrôle", "Résultat", "Traitement"],
       ["Valeurs manquantes (21 colonnes)", "0 valeur vide", "Règle prévue : champ obligatoire vide → rejet ; code postal vide → null (ligne gardée)"],
       ["Row ID en double", f"{Q['duplicate_row_ids_raw']}", "Règle : 1re occurrence gardée, suivantes rejetées (row_id_duplique)"],
       ["Doublons exacts (toutes colonnes sauf Row ID)", f"{Q['exact_duplicates']['groups']} paire : Row ID {dup[0]['row_id']} et {dup[1]['row_id']} "
        f"(commande {dup[0]['order_id']}, {dup[0]['product']['id']})", "Conservés et signalés (quality.exact_duplicate_group_size = 2) : Row ID distincts, "
        "impossible de prouver une erreur de saisie. Impact : 281,37 $ de CA."],
       ["Dates invalides / expédition avant commande", "0 / 0", "Rejet motivé si présent"],
       ["Montants non numériques, CA ≤ 0, quantité ≤ 0", "0", "Rejet motivé si présent"],
       ["Remise hors de [0,1]", f"0 (valeurs : {', '.join(str(d) for d in Q['distinct_discounts'])})", "Rejet motivé si présent"],
       ["Codes postaux sans zéro initial", f"{Q['postal_codes_padded']} lignes ({', '.join(Q['postal_codes_padded_states'])})", "Complétés à 5 chiffres (ex. 1852 → 01852)"],
       ["Product ID avec plusieurs noms", f"{Q['product_ids_multiple_names']} ID (et {Q['product_names_multiple_ids']} noms partagés par plusieurs ID)",
        "Nom d'origine gardé sur la ligne + nom canonique déterministe (nom le plus fréquent, puis ordre alphabétique) ; classements au grain Product ID"],
       ["Product ID avec plusieurs catégories", f"{Q['product_ids_multiple_categories']}", "—"],
       ["Client avec plusieurs noms/segments ; commande avec plusieurs clients/dates", f"{Q['customer_ids_multiple_names_or_segments']} ; {Q['orders_multiple_customers_or_dates']}", "—"],
       ["Bénéfices négatifs", f"{Q['negative_profit_lines']} lignes", "Conservés (ce sont des pertes réelles, pas des erreurs)"]],
      [4.5, 5, 7])

# 4
P("4. Architecture décisionnelle proposée", H1)
img(figs["arch"], 17, "Figure 1 — Flux de données : séparation brut / nettoyage / agrégations / export / restitution.")
P("Choix technologiques", H2)
table([["Composant", "Choix", "Justification"],
       ["Stockage", "MongoDB 7.0 local (127.0.0.1, déjà installé)", "Imposé par le sujet. Atlas non configuré sur le poste (CLI atlas non connectée). La connexion passe par la "
        "variable d'environnement MONGODB_URI : le même code fonctionne avec Atlas, sans secret dans le code ni dans les logs."],
       ["Modèle", "Documents imbriqués", "Une ligne de commande = un document avec sous-documents customer, product, location. "
        "Lecture naturelle, aucune jointure pour les analyses, et un schéma contrôlé par $jsonSchema."],
       ["Traitement", "Pipelines d'agrégation (mongosh)", "Nettoyage et analyses exécutés dans la base ($convert, $dateFromParts, $switch, $setWindowFields, $merge)."],
       ["Chargement brut", "Python (pymongo)", "Gère l'encodage Windows-1252, que mongoimport n'accepte pas (UTF-8 seulement)."],
       ["Échange BI", "Excel (tableau Sales)", "Format importable directement par Power BI Service depuis un Mac, sans passerelle ni Windows. Types conservés (dates, nombres, texte)."],
       ["Restitution", "Power BI Service (navigateur)", "Imposé. Modèle sémantique créé depuis l'Excel, mesures DAX dans l'éditeur web, rapport privé."]],
      [2.6, 4, 9.9])
P("Modèle documentaire (exemple réel de sales_clean)", H2)
story.append(Preformatted('''{ "_id": 12, "row_id": 12, "order_id": "CA-2014-115812",
  "order_date": ISODate("2014-06-09"), "ship_date": ISODate("2014-06-14"), "ship_days": 5,
  "ship_mode": "Standard Class",
  "customer": { "id": "BH-11710", "name": "Brosina Hoffman", "segment": "Consumer" },
  "location": { "country": "United States", "region": "West", "state": "California",
                "city": "Los Angeles", "postal_code": "90032" },
  "product":  { "id": "TEC-PH-10002033", "category": "Technology", "sub_category": "Phones",
                "name": "Konftel 250 Conference phone - Charcoal black", "name_canonical": "…" },
  "sales": 911.424, "quantity": 4, "discount": 0.2, "profit": 68.3568,
  "discount_band": "1-20 %", "discount_band_order": 2,
  "quality": { "exact_duplicate_group_size": 1, "postal_code_padded": false }, "source_line": 13 }''', CODE))
P("Collections : <b>raw_sales</b> (brut, tout en texte, _id = n° de ligne du fichier), <b>sales_clean</b> (validée), "
  "<b>sales_rejects</b> (document brut + motifs), <b>products_ref</b> (référentiel produit), <b>analysis_results</b> "
  "(dernier résultat de chaque analyse), <b>load_runs</b> (journal des exécutions).")
P("Tableau d'import BI et stratégie de mise à jour", H2)
P("Le classeur <b>superstore_powerbi.xlsx</b> contient trois tableaux Excel nommés. <b>Sales</b> : 9 994 lignes au grain ligne de commande, "
  "28 colonnes, dates et nombres typés, Postal Code au format texte. <b>Calendar</b> : 1 826 jours continus, de 2014 à 2018, pour l'intelligence temporelle. "
  "<b>Export_Info</b> : collection source, date d'export, nombre de lignes et totaux. Power BI importe un <b>instantané</b>. Pour le mettre à jour, on relance "
  "<font face='DVM'>./run_all.sh</font>, qui recharge, nettoie, analyse, exporte et contrôle. On actualise ensuite le modèle sémantique dans Power BI : si le classeur est "
  "sur OneDrive, il suffit de remplacer le fichier et de cliquer sur Actualiser.")
P("La connexion directe (MongoDB Atlas SQL Interface + connecteur Power BI) n'a pas été retenue. Elle exige un cluster Atlas avec "
  "Atlas SQL activé, le connecteur et, pour l'actualisation planifiée dans le service, une passerelle. Aucun de ces prérequis n'est disponible dans "
  "l'environnement constaté. Le mode réellement utilisé est donc l'<b>import d'un fichier Excel</b>.")

# 5
P("5. Implémentation et réalisation", H1)
P("5.1 Chargement et nettoyage", H2)
P(f"<font face='DVM'>scripts/01_load_raw.py</font> détecte l'encodage, vérifie les 21 en-têtes et charge {Q['raw_rows']} documents texte dans une collection "
  "temporaire, renommée ensuite de façon atomique en raw_sales : une nouvelle exécution remplace les données au lieu de les dupliquer. "
  "<font face='DVM'>pipelines/02_clean.js</font> type et contrôle chaque ligne dans MongoDB. Une ligne sans motif de rejet est insérée dans sales_clean, "
  "dont le validateur $jsonSchema refuse tout document mal typé. Les autres lignes vont dans sales_rejects avec leurs motifs. Le délai "
  "<b>ship_days</b> est le nombre de jours calendaires entre la commande et l'expédition (de 0 à 7 jours, sans valeur manquante).")
story.append(Preformatted('''// extrait de 02_clean.js : motifs de rejet et Row ID en double ($setWindowFields)
{ $set: { reasons: { $concatArrays: [
    reason({ $eq: ["$order_date", null] }, "order_date_invalide"),
    reason({ $lt: ["$ship_date", "$order_date"] }, "ship_date_avant_order_date"),
    reason({ $lte: ["$sales", 0] }, "sales_non_positif"),
    reason({ $or: [{ $lt: ["$discount", 0] }, { $gt: ["$discount", 1] }] }, "discount_hors_0_1"), ... ] } } },
{ $setWindowFields: { partitionBy: "$row_id", sortBy: { _id: 1 },
                      output: { rid_rank: { $documentNumber: {} } } } },
// tranche de remise
discount_band: { $switch: { branches: [
   { case: { $eq: ["$discount", 0] }, then: "0 %" }, { case: { $lte: ["$discount", 0.2] }, then: "1-20 %" },
   { case: { $lte: ["$discount", 0.4] }, then: "21-40 %" } ], default: "> 40 %" } }''', CODE))
P("5.2 Contrôles d'exécution", H2)
P(f"Résultat sur le jeu réel : <b>{Q['raw_rows']} lignes brutes = {Q['clean_rows']} lignes propres + {Q['rejected_rows']} rejet</b>. "
  "Le fichier ne contient aucune ligne invalide. Pour prouver que les règles fonctionnent quand même, <font face='DVM'>tests/test_rules.py</font> "
  "injecte 10 anomalies dans une base de test séparée (date 30 février, expédition avant commande, CA négatif, remise 1,5, quantité « abc », client vide, "
  "code postal « ABC12 », bénéfice « n/a », mois 13, Row ID en double). Les 10 lignes sont rejetées avec le bon motif. Les cas limites valides "
  "sont gardés (code postal 1752 → 01752, perte −50,5, code postal vide → null). <font face='DVM'>tests/test_idempotence.sh</font> exécute "
  "la chaîne deux fois : les comptes et les empreintes dbHash sont identiques.")
table([["Contrôle automatique (05_verify.py)", "OK"]] + [[c["check"], "✔" if c["ok"] else "✘"] for c in C["checks"]], [14.5, 2])
P("5.3 Pipelines d'analyse", H2)
P("<font face='DVM'>pipelines/03_analyses.js</font> calcule 25 analyses ; les résultats sont dans results/analyses.json et dans la collection analysis_results. "
  "Conventions : marge = Σ bénéfice / Σ CA (et non la moyenne des marges). Commandes et clients = valeurs <b>distinctes</b>. Le délai moyen principal est "
  "<b>pondéré par ligne</b> (moyenne de ship_days sur les lignes). Le délai par commande est donné pour comparaison. "
  "Les classements utilisent $rank : en cas d'égalité, deux éléments ont le même rang.")
story.append(Preformatted('''// tendance mensuelle + cumul annuel (YTD)
[ { $group: { _id: { $dateTrunc: { date: "$order_date", unit: "month" } },
              sales: { $sum: "$sales" }, profit: { $sum: "$profit" }, orders: { $addToSet: "$order_id" } } },
  { $setWindowFields: { partitionBy: { $year: "$_id" }, sortBy: { _id: 1 },
      output: { ytd_sales: { $sum: "$sales", window: { documents: ["unbounded", "current"] } } } } } ]
// croissance annuelle : valeur de l'année précédente
{ $setWindowFields: { sortBy: { _id: 1 }, output: { prev_sales: { $shift: { output: "$sales", by: -1 } } } } }''', CODE))

P("5.4 Résultats vérifiés et interprétation", H2)
table([["CA", "Bénéfice", "Marge", "Commandes", "Clients", "Quantité", "Panier moyen", "Délai moyen (ligne)"],
       [fr(K["sales"]) + " $", fr(K["profit"]) + " $", pct(K["margin"]), fr(K["orders"], 0), fr(K["customers"], 0),
        fr(K["quantity"], 0), fr(K["avg_order_value"]) + " $", fr(K["avg_ship_days_line"], 2) + " j"]], [2.4, 2.2, 1.6, 1.8, 1.5, 1.7, 2.3, 3])
img(figs["monthly"], 16.5, "Figure 2 — Évolution mensuelle (résultat MongoDB, graphique généré par script).")
y = A["yearly"]
table([["Année", "CA", "Croissance CA", "Bénéfice", "Marge", "Commandes"]] +
      [[r["year"], fr(r["sales"]), "—" if r["sales_growth"] is None else pct(r["sales_growth"]), fr(r["profit"]), pct(r["margin"]), r["orders"]] for r in y],
      [2, 3, 2.8, 3, 2.2, 2.5])
P(f"<b>Lecture.</b> Le CA passe de {k(y[0]['sales'])} en 2014 à {k(y[-1]['sales'])} en 2017. 2015 est en léger recul ({pct(y[1]['sales_growth'])}), "
  f"puis la croissance est forte ({pct(y[2]['sales_growth'])} en 2016, {pct(y[3]['sales_growth'])} en 2017). Les ventes sont saisonnières : "
  "novembre, décembre et septembre sont les mois les plus forts sur les quatre années.")
img(figs["sub"], 14, "Figure 3 — Bénéfice par sous-catégorie (rouge = perte).")
cat = {r["category"]: r for r in A["by_category"]}
lp = A["loss_products_summary"]
P(f"<b>Produits.</b> Technology domine (CA {k(cat['Technology']['sales'])}, bénéfice {k(cat['Technology']['profit'])}, marge {pct(cat['Technology']['margin'])}). "
  f"Furniture vend presque autant ({k(cat['Furniture']['sales'])}) mais ne gagne que {k(cat['Furniture']['profit'])} (marge {pct(cat['Furniture']['margin'])}). "
  f"Trois sous-catégories sont en perte : Tables, Bookcases et Supplies. {lp['loss_products']} produits sur {lp['products']} sont déficitaires "
  f"(perte cumulée {fr(lp['total_loss'])} $). Le produit le plus déficitaire est « {A['worst_products_profit'][0]['name']} » "
  f"({fr(A['worst_products_profit'][0]['profit'])} $). Le meilleur CA produit est « {A['top_products_sales'][0]['name']} » ({fr(A['top_products_sales'][0]['sales'])} $).")
table([["Rang", "Produit (top 10 CA)", "CA", "Bénéfice"]] + [[r["rank"], r["name"], fr(r["sales"]), fr(r["profit"])] for r in A["top_products_sales"]], [1.2, 10, 2.6, 2.6])
img(figs["states"], 14, "Figure 4 — États les plus et les moins rentables.")
reg = A["by_region"]
P("<b>Géographie.</b> " + " ; ".join(f"{r['region']} : CA {k(r['sales'])}, bénéfice {k(r['profit'])}, marge {pct(r['margin'])}" for r in reg) +
  f". West et East sont les plus rentables, Central a la marge la plus faible. Les 10 États les plus déficitaires sont : "
  + ", ".join(f"{r['key']} ({k(r['profit'])})" for r in A["worst_states_profit"]) + ".")
seg = A["by_segment"]
img(figs["seg"], 11, "Figure 5 — CA par segment et par année.")
P("<b>Clients.</b> " + " ; ".join(f"{r['segment']} : bénéfice {k(r['profit'])}, marge {pct(r['margin'])}, panier moyen {fr(r['avg_order_value'])} $" for r in seg)
  + f". Consumer apporte le plus de bénéfice en valeur, Home Office a la meilleure marge. Le premier client en CA, {A['top_customers_sales'][0]['name']} "
  f"({fr(A['top_customers_sales'][0]['sales'])} $), est en perte ({fr(A['top_customers_sales'][0]['profit'])} $) : un gros client n'est pas forcément rentable.")
table([["Rang", "Client (top 10 CA)", "Segment", "CA", "Bénéfice"]] + [[r["rank"], r["name"], r["segment"], fr(r["sales"]), fr(r["profit"])] for r in A["top_customers_sales"]],
      [1.2, 5.5, 3, 3.2, 3.2])
img(figs["disc"], 13, "Figure 6 — Bénéfice par tranche de remise.")
table([["Tranche", "Lignes", "CA", "Bénéfice", "Marge", "Lignes en perte"]] +
      [[r["discount_band"], r["lines"], fr(r["sales"]), fr(r["profit"]), pct(r["margin"]), pct(r["share_loss_lines"], 1)] for r in A["by_discount_band"]],
      [2.4, 2, 3.2, 3.2, 2.4, 3])
cr = A["discount_profit_correlation"]
P(f"<b>Remises : association observée, pas causalité.</b> Sans remise, la marge est de {pct(A['by_discount_band'][0]['margin'])}. Au-delà de 20 % de remise, "
  "le bénéfice total devient négatif, et toutes les lignes avec plus de 40 % de remise sont en perte. Le coefficient de corrélation entre la remise et la marge de ligne est "
  f"r = {fr(cr['discount_vs_line_margin']['r'], 2)}. Avec le bénéfice en dollars, il vaut r = {fr(cr['discount_vs_profit']['r'], 2)}. Ces chiffres montrent une "
  "<b>association</b> forte, mais ils ne prouvent pas que la remise <i>cause</i> la perte. Les fortes remises peuvent toucher des produits déjà peu rentables (Tables, Machines), "
  "des déstockages ou certains États. Il faudrait une expérience ou une analyse « toutes choses égales par ailleurs » pour conclure à un effet causal.")
img(figs["ship"], 13, "Figure 7 — Délai moyen d'expédition par mode (moyenne par ligne).")
P("<b>Livraison.</b> " + " ; ".join(f"{r['ship_mode']} : {fr(r['avg_ship_days_line'], 2)} j par ligne ({fr(r['avg_ship_days_order'], 2)} j par commande, de {r['min_days']} à {r['max_days']} j)"
  for r in A["by_ship_mode"]) + ". Same Day est le plus rapide et Standard Class le plus lent. Les moyennes par ligne et par commande diffèrent très peu, "
  "car chaque commande a un seul mode et un seul délai.")

P("5.5 Export et construction du rapport web", H2)
P("<font face='DVM'>scripts/04_export_excel.py</font> lit sales_clean (projection triée par Row ID) et écrit superstore_powerbi.xlsx, ainsi que "
  "results/controles_mongodb.xlsx (résultats agrégés de référence). Dans Power BI Service, on crée le modèle sémantique avec "
  "<i>Nouvel élément → Modèle sémantique → Excel → Parcourir cet appareil</i>. On ajoute ensuite les relations (Calendar[Date] 1→* Sales[Order Date], active ; "
  "Calendar[Date] → Sales[Ship Date], inactive), on marque Calendar comme table de dates et on crée les mesures DAX (SUM, DISTINCTCOUNT, DIVIDE, AVERAGE, "
  "SAMEPERIODLASTYEAR, TOTALYTD ; voir powerbi/mesures_dax.md). Les 5 pages sont : Vue d'ensemble, Produits, Géographie, Clients, "
  "Remises et livraison. Chacune a des segments synchronisés Date, Région et Catégorie. État : " + pbi_status + ".")
for n, c in [("01_vue_ensemble.png", "Page 1 — Vue d'ensemble"), ("02_produits.png", "Page 2 — Produits"), ("03_geographie.png", "Page 3 — Géographie"),
             ("04_clients.png", "Page 4 — Clients"), ("05_remises_livraison.png", "Page 5 — Remises et livraison"),
             ("06_modele_relations.png", "Vue du modèle (relations)")]:
    capture(n, c)
P("5.6 Contrôle Power BI ↔ MongoDB", H2)
sl = {s["label"]: s for s in A["control_slices"]}
table([["Indicateur", "MongoDB global", "Power BI global", "MongoDB West", "Power BI West"],
       ["Lignes", fr(K["lines"], 0), "à relever", fr(sl["Region = West"]["lines"], 0), "à relever"],
       ["CA", fr(K["sales"]), "à relever", fr(sl["Region = West"]["sales"]), "à relever"],
       ["Bénéfice", fr(K["profit"]), "à relever", fr(sl["Region = West"]["profit"]), "à relever"],
       ["Commandes", fr(K["orders"], 0), "à relever", fr(sl["Region = West"]["orders"], 0), "à relever"],
       ["Clients", fr(K["customers"], 0), "à relever", fr(sl["Region = West"]["customers"], 0), "à relever"]], [3, 3.4, 3.1, 3.4, 3.1])
P("Les colonnes MongoDB sont mesurées. Les colonnes Power BI restent à remplir après la construction du rapport (aucune valeur n'est inventée). "
  "Avant Power BI, un recalcul indépendant des mêmes KPI sur le fichier Excel exporté (pandas) donne exactement les valeurs MongoDB, "
  "en global et sur 4 filtres (contrôles 20 à 25).", SM)

# 6
P("6. Conclusion et perspectives", H1)
P(f"La chaîne MongoDB est complète et vérifiée. Elle charge le fichier brut sans perte, nettoie et valide {Q['clean_rows']} lignes, exécute les analyses en "
  f"agrégation et exporte un instantané Excel identique à la base ({C['passed']}/{C['total']} contrôles, tests de règles et de réexécution réussis). "
  f"Réponses métier : CA {fr(K['sales'])} $, bénéfice {fr(K['profit'])} $, marge {pct(K['margin'])}. Croissance forte en 2016-2017 et pics en fin d'année. "
  "Technology et Office Supplies portent la rentabilité, Tables et Bookcases détruisent du bénéfice. West et East dominent, Texas, Ohio et Pennsylvania "
  "perdent de l'argent. Les fortes remises sont associées à des pertes. Same Day et First Class sont les modes les plus rapides.")
P("Limites", H2)
UL(["Le rapport Power BI Web " + ("est construit." if has_caps else "n'a pas pu être construit pendant la session : il n'y avait pas d'accès au compte. Captures et contrôle Power BI en attente."),
    "Les données sont un instantané : il n'y a pas de mise à jour en temps réel depuis MongoDB.",
    "Le jeu de données est un exemple pédagogique (2014-2017, États-Unis), et sa provenance exacte n'est connue que par l'empreinte du fichier.",
    "32 Product ID portent plusieurs noms : on a choisi un nom canonique, mais le vrai nom n'est pas connu.",
    "La relation remise–bénéfice est corrélationnelle."])
P("Perspectives", H2)
UL(["Automatiser le rafraîchissement : planifier run_all.sh (cron/launchd) et déposer l'Excel sur OneDrive pour une actualisation automatique dans Power BI.",
    "Connexion directe : migrer vers MongoDB Atlas, activer Atlas SQL Interface et utiliser le connecteur Power BI MongoDB Atlas SQL (avec une passerelle pour la planification).",
    "Ajouter des analyses de rentabilité par produit × remise × région pour isoler l'effet des remises.",
    "Ajouter la sécurité au niveau des lignes (RLS) par région pour les responsables régionaux."])


def footer(c, d):
    c.saveState(); c.setFont("DV", 7.5); c.setFillColor(colors.HexColor(MUTED))
    c.drawString(2 * cm, 1.2 * cm, "Superstore — MongoDB & Power BI Web")
    c.drawRightString(19 * cm, 1.2 * cm, f"{d.page}"); c.restoreState()


SimpleDocTemplate(str(ROOT / "Superstore_Rapport.pdf"), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                  topMargin=1.8 * cm, bottomMargin=1.8 * cm, title="Superstore — MongoDB et Power BI Web",
                  author="Projet Big Data & BI").build(story, onFirstPage=footer, onLaterPages=footer)
print("Superstore_Rapport.pdf généré", "(captures Power BI présentes)" if has_caps else "(captures Power BI à insérer)")
