#!/usr/bin/env bash
# Chaîne complète : CSV -> MongoDB (brut, nettoyé) -> agrégations -> Excel -> contrôles.
# Usage : ./run_all.sh            (instance locale mongodb://127.0.0.1:27017)
#         MONGODB_URI=... ./run_all.sh   (ex. Atlas ; la valeur n'est jamais affichée)
# Optionnel : PYTHON=/chemin/vers/python (doit avoir pymongo, pandas, openpyxl)
set -euo pipefail
cd "$(dirname "$0")"
[ -f .env ] && set -a && . ./.env && set +a          # .env est ignoré par git
export MONGODB_URI="${MONGODB_URI:-mongodb://127.0.0.1:27017}"
PY="${PYTHON:-$(command -v python3)}"
if ! "$PY" -c "import pymongo, pandas, openpyxl" 2>/dev/null; then
  [ -x /opt/anaconda3/bin/python ] && PY=/opt/anaconda3/bin/python
fi
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
RESULTS="${SUPERSTORE_RESULTS:-results}"; mkdir -p "$RESULTS/runs/$STAMP"

echo "== 1/5 Chargement brut (raw_sales)";      "$PY" scripts/01_load_raw.py
echo "== 2/5 Nettoyage (sales_clean, sales_rejects)"
mongosh "$MONGODB_URI" --quiet --file pipelines/02_clean.js > "$RESULTS/audit_qualite.json"
echo "   audit -> $RESULTS/audit_qualite.json"
echo "== 3/5 Analyses MongoDB"
mongosh "$MONGODB_URI" --quiet --file pipelines/03_analyses.js > "$RESULTS/analyses.json"
echo "   résultats -> $RESULTS/analyses.json (+ collection analysis_results)"
echo "== 4/5 Export Excel";                     "$PY" scripts/04_export_excel.py
echo "== 5/5 Contrôles";                         "$PY" scripts/05_verify.py
cp "$RESULTS"/audit_qualite.json "$RESULTS"/analyses.json "$RESULTS"/controles.json "$RESULTS/runs/$STAMP/"
echo "Terminé. Historique de l'exécution : $RESULTS/runs/$STAMP"
