# Superstore · MongoDB et Power BI Service

Projet universitaire de **MOUATE ALAA EDDINE et MASSOUANE ABDELATI**, Master ISI, Informatique décisionnelle et Big Data. Le projet analyse les ventes et la rentabilité de Sample Superstore aux États-Unis entre 2014 et 2017.

**CSV → MongoDB → export Excel → Power BI Service**

![Architecture du projet](results/figures/00_architecture.png)

## Reproduire le projet

Prérequis sur macOS ou Linux. Installez Python 3.11 ou plus récent, MongoDB 7.0 ou plus récent et `mongosh`. Démarrez une instance MongoDB locale accessible sur le port 27017. Exécutez ces commandes depuis la racine du dépôt.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export PYTHON="$PWD/.venv/bin/python"
export SUPERSTORE_DB=superstore_demo
./run_all.sh
```

La commande recharge le CSV, nettoie les données dans MongoDB, exécute les agrégations, régénère `superstore_powerbi.xlsx` et écrit les contrôles dans `results/`. Elle remplace les collections du projet dans la base sélectionnée. Utilisez une base dédiée. Le fichier [.gitignore](.gitignore) exclut les secrets et les journaux d'exécution horodatés.

La connexion utilise `mongodb://127.0.0.1:27017` par défaut. Pour une autre instance, fournissez `MONGODB_URI` dans votre environnement. Évitez d'enregistrer cette valeur dans Git.

## Vérifier les résultats

```bash
python tests/test_rules.py
bash tests/test_idempotence.sh
```

Le premier test injecte des anomalies dans une base de test dédiée qu'il supprime ensuite. Le second lance le pipeline deux fois et compare les volumes et les empreintes des collections. Utilisez MongoDB local pour ce test, qui repose sur `dbHash`. Le [détail des 25 contrôles](results/controles.md) et les [sorties de tests](results/tests.txt) sont disponibles.

- **9 994** lignes brutes, **9 994** conservées et **0** rejet sur le fichier de référence.
- **2 297 200,86 $** de ventes, **286 397,02 $** de bénéfice et **12,47 %** de marge.
- **5 009** commandes, **793** clients et **3,96 jours** d'expédition en moyenne par ligne.
- **West** donne **725 457,82 $** de ventes et **108 418,45 $** de bénéfice. La marge correspond au bénéfice total divisé par les ventes totales.

## Power BI Service

Le [rapport privé « Superstore - MongoDB »](https://app.powerbi.com/groups/me/reports/393ca04d-6d07-4e41-b521-23f214507d11) comporte cinq pages. Son ouverture dépend des droits Power BI de votre compte. La section 5 du rapport PDF contient les captures et la comparaison des KPI avec MongoDB réalisée le 23 novembre 2026.

Le modèle importe les tables **Sales** et **Calendar** du classeur Excel. Dans la configuration utilisée pour ce projet, Power Query Online lit le [classeur d'exemple hébergé sur GitHub](https://raw.githubusercontent.com/MOUATEAlaaeddine/superstore-powerbi-data/main/superstore_powerbi.xlsx). Pour actualiser ce modèle, régénérez le classeur, remplacez le fichier à l'emplacement source et déclenchez une actualisation du modèle sémantique. Consultez le [guide Power BI](powerbi/GUIDE_POWERBI_WEB.md) et les [mesures DAX](powerbi/mesures_dax.md).

## Structure et livrables

- [data/](data/) contient le CSV et sa [provenance](data/SOURCE.md).
- [scripts/](scripts/) et [pipelines/](pipelines/) contiennent l'import, le nettoyage, les agrégations, l'export et la réconciliation.
- [results/](results/) contient l'audit, les analyses et les preuves d'exécution.
- [superstore_powerbi.xlsx](superstore_powerbi.xlsx) est le classeur prêt pour Power BI.
- [Rapport enrichi](Rapport_Projet_Superstore_MOUATE_MASSOUANE_Enrichi.pdf) et [source LaTeX](rapport_latex_enrichi/rapport.tex).
- [Fiche de projet](Fiche_Projet_Superstore_MOUATE_MASSOUANE.pdf) et [source LaTeX](Fiche_Projet_Superstore_MOUATE_MASSOUANE.tex).
- [Fiche de soutenance](Superstore_Fiche_Orale_MOUATE_MASSOUANE.pdf).
