# Superstore · MongoDB et Power BI Service

Projet universitaire de **MOUATE ALAA EDDINE et MASSOUANE ABDELATI**, Master ISI, Informatique décisionnelle et Big Data. Il analyse les ventes et la rentabilité de Sample Superstore aux États-Unis entre 2014 et 2017.

**CSV → MongoDB → export Excel → Power BI Service**

![Architecture du projet](results/figures/00_architecture.png)

## Documents

- [Rapport enrichi](Rapport_Projet_Superstore_MOUATE_MASSOUANE_Enrichi.pdf) avec les captures Power BI, le contrôle des KPI et l'analyse des remises.
- [Source LaTeX du rapport](rapport_latex_enrichi/rapport.tex).
- [Fiche de projet](Fiche_Projet_Superstore_MOUATE_MASSOUANE.pdf) avec la description, les outils, la méthodologie et les difficultés.
- [Fiche de soutenance](Superstore_Fiche_Orale_MOUATE_MASSOUANE.pdf).
- [Rapport technique complémentaire](Superstore_Rapport.pdf) et [note sur l'état du projet](Etat_Projet_PowerBI.docx).

## Consulter les données et le rapport

Le [classeur Excel](superstore_powerbi.xlsx) contient les tables **Sales**, **Calendar** et **Export_Info**. Le [guide Power BI](powerbi/GUIDE_POWERBI_WEB.md) décrit le modèle, les filtres et la construction des cinq pages. Les captures du rapport enrichi permettent de consulter les résultats sans compte Power BI. L'ouverture du rapport interactif dépend des droits dans Power BI Service.

Le dépôt conserve le [CSV](data/Sample%20-%20Superstore.csv), les [pipelines MongoDB](pipelines/), les [scripts d'export et de contrôle](scripts/) et les [résultats d'analyse](results/analyses.json). Pour une nouvelle présentation, partir du classeur fourni. Les étapes de nettoyage et d'agrégation sont décrites dans le rapport enrichi. Les scripts conservés dépendent de modules et d'étapes d'import qui ont été retirés de cette version du dossier.

## Résultats

- **9 994** lignes de commande analysées, **5 009** commandes et **793** clients.
- **2 297 200,86 $** de chiffre d'affaires, **286 397,02 $** de bénéfice et **12,47 %** de marge.
- **3,96 jours** de délai d'expédition en moyenne par ligne de commande.
- Le filtre **West** donne **725 457,82 $** de ventes et **108 418,45 $** de bénéfice.
