# Guide Power BI Service (app.powerbi.com) — rapport Superstore

> État : cette partie n'a **pas encore été réalisée**. La session de travail n'avait pas accès à un navigateur connecté à votre compte Power BI.
> Toutes les données, mesures et valeurs de contrôle sont prêtes. Suivez ces étapes (environ 45 à 60 min), puis prenez les captures listées à la fin.
> Procédure vérifiée dans la documentation Microsoft Learn (« Create a report from an Excel file in the Power BI service », « Edit data models in the Power BI service »), consultée le 23/11/2026.

## 0. Pré-requis
- Compte école ou professionnel Microsoft 365 avec accès à Power BI (une licence gratuite suffit pour « Mon espace de travail » ; le partage demande Pro, PPU ou une capacité Fabric).
- Fichier `superstore_powerbi.xlsx` régénéré par `./run_all.sh` (feuille Export_Info = date de l'instantané).

## 1. Créer le modèle sémantique depuis Excel
1. Ouvrir https://app.powerbi.com → se connecter avec le compte école → **Mon espace de travail** (ou un espace de travail du cours).
2. **+ Nouvel élément** (*New item*) → **Modèle sémantique** (*Semantic model*) → **Excel** → **Parcourir cet appareil** (*Browse this device*) → choisir `superstore_powerbi.xlsx`.
3. Power BI importe les **tableaux Excel** : `Sales`, `Calendar`, `Export_Info`. Le modèle s'appelle `superstore_powerbi`.
   - Ne pas utiliser le bouton **Charger** (*Upload*) → **Parcourir** : il ouvre le classeur dans Excel Online au lieu de créer un modèle.

## 2. Modéliser (éditeur de modèle web)
Dans l'espace de travail, cliquer sur **…** à côté du modèle `superstore_powerbi` → **Ouvrir le modèle sémantique** (*Open semantic model*), puis passer en mode **Modification** (*Editing*) en haut à droite. Les modifications sont enregistrées automatiquement et ne peuvent pas être annulées.

1. **Types de colonnes** (volet Propriétés) : `Sales[Order Date]`, `Sales[Ship Date]`, `Calendar[Date]` = **Date** ; `Sales[Postal Code]` = **Texte**. Si Postal Code apparaît en nombre entier, le passer en Texte : les zéros initiaux (ex. 01852) ne sont pas récupérables après conversion en nombre. Dans ce cas, refaire l'import, et la carte utilise de toute façon `State`.
2. **Relations** (**Gérer les relations** → **Nouvelle relation**) :
   - `Calendar[Date]` (1) → `Sales[Order Date]` (*) — cardinalité **Un à plusieurs**, filtrage **Unique** (*Single*), **active**.
   - `Calendar[Date]` (1) → `Sales[Ship Date]` (*) — Un à plusieurs, Unique, **décocher « Rendre cette relation active »**.
   - `Export_Info` : aucune relation.
3. **Table de dates** : clic droit sur `Calendar` → **Marquer comme table de dates** → colonne `Date`.
4. **Catégories de données** (volet Propriétés → Catégorie de données) : `Sales[State]` = **État ou province** ; `Sales[City]` = **Ville** ; `Sales[Postal Code]` = **Code postal** ; `Sales[Country]` = **Pays/région**.
5. **Tri** : les libellés `Calendar[Year-Month]` (2016-01) et `Calendar[Month Label]` (01 janv.) se trient déjà correctement. Si **Trier par colonne** est disponible, trier `Calendar[Month Name]` par `Calendar[Month Number]`.
6. **Masquer** (clic droit → Masquer dans la vue rapport) : `Sales[Discount Band Order]`, `Sales[Duplicate Group Size]`, `Calendar[Weekday Number]`.
7. **Mesures** : sélectionner `Sales` → **Nouvelle mesure** → coller les formules de `powerbi/mesures_dax.md` une par une, et régler le format dans le volet Propriétés.
8. **Résumé par défaut** : `Sales[Row ID]`, `Sales[Order Year]`, `Calendar[Year]` → **Ne pas résumer**.

## 3. Créer le rapport
Dans l'éditeur de modèle : **Nouveau rapport** (*New report*). Ou dans l'espace de travail : **…** sur le modèle → **Créer un rapport**.
Thème : **Affichage → Thèmes** → un thème sobre (ex. « Executive »). Couleurs : bleu `#1F6F8B` (ventes), vert `#2E8B57` (bénéfice) et **rouge `#C0392B` réservé aux pertes**.

### Segments communs (à placer en haut de chaque page, même position)
- **Date** : segment sur `Calendar[Date]`, style « Entre » (*Between*).
- **Région** : segment `Sales[Region]`, liste déroulante.
- **Catégorie** : segment `Sales[Category]`, liste déroulante.
- Synchroniser : **Affichage → Synchroniser les segments**, cocher les 5 pages pour les trois segments.
- Ajouter sur chaque page une **zone de texte** titre et une phrase d'interprétation (textes proposés ci-dessous, issus des résultats MongoDB).
- Pied de page : carte `Export Timestamp` intitulée « Instantané MongoDB du ».

### Page 1 — Vue d'ensemble
| Visuel | Champs |
|---|---|
| 5 cartes (ou carte multiligne) | `Total Sales`, `Total Profit`, `Profit Margin %`, `Total Orders`, `Total Customers` |
| Graphique en courbes | Axe X : `Calendar[Year-Month]` (ou la hiérarchie Year → Quarter → Month Label pour l'exploration) ; Y : `Total Sales`, `Total Profit` |
| Histogramme groupé | Axe X : `Calendar[Year]` ; Y : `Total Sales`, `Sales LY` ; info-bulle : `Sales YoY %` |
| Anneau | Légende : `Sales[Category]` ; Valeurs : `Total Sales` |
| Carte | `Sales YTD` |
Texte : « CA 2,30 M$, bénéfice 286,4 k$, marge 12,47 %. Croissance 2016 +29,5 %, 2017 +20,4 %. 2015 est en léger recul (−2,8 %). Pics de ventes en septembre, novembre et décembre. »

### Page 2 — Produits
| Visuel | Champs / réglages |
|---|---|
| Barres groupées | Axe Y : `Sales[Sub-Category]` ; X : `Total Sales` ; tri décroissant |
| Barres groupées | Axe Y : `Sales[Sub-Category]` ; X : `Total Profit` ; **Mise en forme → Barres → Couleur → fx** → Style « Valeur du champ » → `Profit Color` (rouge si perte) |
| Tableau « Top 10 produits » | `Sales[Product Name Canonical]`, `Total Sales`, `Total Profit` ; volet Filtres → `Product Name Canonical` → **N premiers**, Haut 10 par `Total Sales` |
| Tableau « Produits déficitaires » | `Sales[Product Name Canonical]`, `Sales[Sub-Category]`, `Total Profit` ; filtre de visuel `Total Profit` **est inférieur à 0** ; tri croissant ; mise en forme conditionnelle rouge |
Texte : « Copiers est la sous-catégorie la plus rentable (55,6 k$). Tables (−17,7 k$), Bookcases (−3,5 k$) et Supplies (−1,2 k$) sont en perte. 300 produits sur 1 862 sont déficitaires (−76,7 k$ cumulés). »

### Page 3 — Géographie
| Visuel | Champs / réglages |
|---|---|
| Carte choroplèthe (*Filled map*) ou Azure Maps | Emplacement : `Sales[Country]` puis `Sales[State]` (contexte pays pour le géocodage) ; Couleur : `Total Profit` → mise en forme divergente rouge (min) / blanc (0) / vert (max). Si les cartes sont désactivées par l'administrateur, remplacer par des barres `State` × `Total Profit` triées. |
| Barres groupées | Axe Y : `Sales[Region]` ; X : `Total Sales`, `Total Profit` |
| Tableau « 10 pires États » | `Sales[State]`, `Sales[Region]`, `Total Sales`, `Total Profit`, `Profit Margin %` ; filtre `State` → **N premiers**, **Bas** 10 par `Total Profit` |
Texte : « West (108,4 k$) et East (91,5 k$) dégagent le plus de bénéfice. Central a la marge la plus faible (7,9 %). Texas (−25,7 k$), Ohio (−17,0 k$) et Pennsylvania (−15,6 k$) sont les États les plus déficitaires. »

### Page 4 — Clients
| Visuel | Champs / réglages |
|---|---|
| Barres « Top 10 clients » | Axe Y : `Sales[Customer Name]` ; X : `Total Sales` ; info-bulle `Total Profit` ; filtre N premiers 10 par `Total Sales` |
| Courbes / histogramme empilé | Axe X : `Calendar[Year]` ; Y : `Total Sales` ; Légende : `Sales[Segment]` |
| Barres | Axe Y : `Sales[Segment]` ; X : `Total Profit`, `Profit Margin %` (info-bulle) |
| Carte | `Avg Order Value` |
Texte : « Consumer apporte le plus de bénéfice (134,1 k$). Home Office a la meilleure marge (14,0 %). Panier moyen 458,61 $. Le 1er client en CA (Sean Miller, 25,0 k$) est en perte (−2,0 k$). »

### Page 5 — Remises et livraison
| Visuel | Champs / réglages |
|---|---|
| Histogramme | Axe X : `Sales[Discount Band]` ; Y : `Total Profit` ; couleur fx `Profit Color` ; info-bulle `Profit Margin %`, `Loss Lines %` |
| Nuage de points | Axe X : `Sales[Discount]` (**Ne pas résumer** ou Moyenne) ; Y : `Sales[Profit]` (Ne pas résumer) ; Valeurs/Détails : `Sales[Row ID]` (1 point par ligne) ; Légende : `Sales[Category]` |
| Barres | Axe Y : `Sales[Ship Mode]` ; X : `Avg Ship Days (ligne)` ; info-bulle `Avg Ship Days (commande)`, `Total Orders` |
Texte : « Association observée (pas causale) : sans remise, marge 29,5 % ; remises > 20 %, bénéfice négatif (−35,8 k$ pour 21-40 %, −99,6 k$ pour > 40 %). Corrélation remise/marge de ligne r = −0,86. Délai moyen par ligne : Same Day 0,04 j, First 2,18 j, Second 3,24 j, Standard 5,01 j. »

## 4. Contrôles à faire dans Power BI (à reporter dans le rapport)
Comparer avec `powerbi/mesures_dax.md` (tableau « Valeurs attendues ») et `results/controles_mongodb.xlsx` :
1. Sans filtre : nombre de lignes (carte `Nombre de Row ID` = **9 994**), `Total Sales` 2 297 200,86, `Total Profit` 286 397,02, `Total Orders` 5 009, `Total Customers` 793.
2. Segment Région = **West** : 725 457,82 / 108 418,45 / 1 611 / 686.
3. Segment Catégorie = **Technology** : 836 154,03 / 145 454,95 / 1 544 / 687.
4. Temps : avec `Calendar[Year]` = 2017, `Sales YoY %` = 20,36 %, `Sales LY` = 609 205,60.
Tout écart doit être noté (cause probable : type de colonne modifié, relation absente, filtre oublié).

## 5. Enregistrer, droits et lien
- **Fichier → Enregistrer** : nom `Superstore - MongoDB`. Le rapport reste dans l'espace de travail et il est **privé** par défaut.
- **Ne pas** utiliser *Fichier → Incorporer le rapport → Publier sur le web (public)*.
- Pour l'enseignant : **Partager** → saisir son adresse de l'établissement → décocher « Autoriser le repartage ». Cela demande une licence Pro, PPU ou Fabric.
- Copier l'URL du rapport (`https://app.powerbi.com/groups/.../reports/...`) dans `README.md` et dans le rapport PDF.
- Optionnel : **Fichier → Télécharger ce fichier → copie .pbix** (si l'option est proposée).

## 6. Mise à jour des données (instantané)
Le rapport importe un instantané de MongoDB. Pour l'actualiser :
1. `./run_all.sh` → régénère `superstore_powerbi.xlsx` depuis `superstore.sales_clean` (25 contrôles).
2. Mettre à jour le modèle. Méthode recommandée : importer le classeur depuis **OneDrive Entreprise / SharePoint** (étape 1 → « Mes fichiers » au lieu de « Parcourir cet appareil »). Il suffit alors d'écraser le fichier sur OneDrive et de cliquer sur **Actualiser** dans le modèle sémantique. Les mesures et le rapport sont conservés, car les noms de tables et de colonnes restent identiques.
   Si le fichier a été importé depuis l'appareil, réimporter `superstore_powerbi.xlsx` sous le même nom et vérifier si le service propose de remplacer le modèle existant. Sinon, recréer le modèle et relier le rapport via **Fichier → Changer de modèle sémantique** (à confirmer dans votre interface, ce point n'a pas pu être testé).
3. Vérifier la carte « Instantané MongoDB du » et les KPI de contrôle.

## 7. Captures à prendre pour le rapport PDF
Enregistrer chaque capture sous `powerbi/captures/` avec exactement ces noms (le script du rapport les insère automatiquement) :
`01_vue_ensemble.png`, `02_produits.png`, `03_geographie.png`, `04_clients.png`, `05_remises_livraison.png`, `06_modele_relations.png` (vue modèle), `07_controle_west.png` (page 1 filtrée sur West).
Sur Mac : `Cmd + Maj + 4`, puis espace pour capturer une fenêtre. Ensuite : `/opt/anaconda3/bin/python scripts/06_report.py`.
