#!/usr/bin/env bash
# Vérifie que deux exécutions successives donnent exactement les mêmes collections
# (comptes + empreinte dbHash du contenu) : le chargement ne duplique rien.
set -euo pipefail
cd "$(dirname "$0")/.."
export MONGODB_URI="${MONGODB_URI:-mongodb://127.0.0.1:27017}"
snap() {
  mongosh "$MONGODB_URI" --quiet --eval '
    const d = db.getSiblingDB(process.env.SUPERSTORE_DB || "superstore");
    const cols = ["raw_sales", "sales_clean", "sales_rejects", "products_ref"];
    const h = d.runCommand({ dbHash: 1, collections: cols }).collections;
    cols.forEach(c => print(c, d[c].countDocuments(), h[c]));'
}
./run_all.sh > /dev/null; A="$(snap)"
./run_all.sh > /dev/null; B="$(snap)"
echo "Exécution 1 :"; echo "$A"; echo "Exécution 2 :"; echo "$B"
if [ "$A" == "$B" ]; then echo "test_idempotence : OK (contenu identique, aucun doublon)"; else echo "test_idempotence : ÉCHEC"; exit 1; fi
