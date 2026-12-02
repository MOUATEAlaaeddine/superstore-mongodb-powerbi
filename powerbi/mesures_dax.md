# Mesures DAX — modèle sémantique `superstore_powerbi`

Tables importées depuis `superstore_powerbi.xlsx` : **Sales** (grain ligne de commande), **Calendar** (dates), **Export_Info** (traçabilité).
Créer les mesures dans la table **Sales** (ruban de l'éditeur de modèle web : sélectionner `Sales` → **Nouvelle mesure**), puis coller chaque formule.

## Mesures de base (exigées par le cahier des charges)

```DAX
Total Sales = SUM ( Sales[Sales] )
Total Profit = SUM ( Sales[Profit] )
Quantity Sold = SUM ( Sales[Quantity] )
Total Orders = DISTINCTCOUNT ( Sales[Order ID] )
Total Customers = DISTINCTCOUNT ( Sales[Customer ID] )
Profit Margin % = DIVIDE ( [Total Profit], [Total Sales] )
Avg Order Value = DIVIDE ( [Total Sales], [Total Orders] )
Avg Ship Days (ligne) = AVERAGE ( Sales[Ship Days] )
```

Formats : `Total Sales`, `Total Profit`, `Avg Order Value` → Devise $ avec 2 décimales ; `Profit Margin %` → Pourcentage 2 décimales ; `Avg Ship Days (ligne)` → Décimal 2 décimales ; nombres entiers pour `Total Orders`, `Total Customers`, `Quantity Sold`.

## Intelligence temporelle (nécessite la relation Calendar → Sales et « Marquer comme table de dates »)

```DAX
Sales LY = CALCULATE ( [Total Sales], SAMEPERIODLASTYEAR ( 'Calendar'[Date] ) )
Sales YoY % = DIVIDE ( [Total Sales] - [Sales LY], [Sales LY] )
Sales YTD = TOTALYTD ( [Total Sales], 'Calendar'[Date] )
Profit LY = CALCULATE ( [Total Profit], SAMEPERIODLASTYEAR ( 'Calendar'[Date] ) )
Profit YoY % = DIVIDE ( [Total Profit] - [Profit LY], [Profit LY] )
```

## Mesures complémentaires (facultatives)

```DAX
-- Délai moyen au niveau COMMANDE (comparaison ; l'indicateur principal reste celui à la ligne)
Avg Ship Days (commande) = AVERAGEX ( VALUES ( Sales[Order ID] ), CALCULATE ( AVERAGE ( Sales[Ship Days] ) ) )

-- Ventes selon la date d'EXPÉDITION (utilise la relation inactive Ship Date)
Sales by Ship Date = CALCULATE ( [Total Sales], USERELATIONSHIP ( Sales[Ship Date], 'Calendar'[Date] ) )

-- Couleur pour la mise en forme conditionnelle « Valeur du champ » : rouge = perte
Profit Color = IF ( [Total Profit] < 0, "#C0392B", "#1F6F8B" )

-- Part des lignes en perte (page Remises)
Loss Lines % = DIVIDE ( COUNTROWS ( FILTER ( Sales, Sales[Profit] < 0 ) ), COUNTROWS ( Sales ) )

-- Date de l'instantané affichée dans le rapport
Export Timestamp = LOOKUPVALUE ( Export_Info[Value], Export_Info[Item], "Export timestamp (UTC)" )
```

## Valeurs attendues (calculées par MongoDB, `results/analyses.json`)

| Mesure | Sans filtre | Region = West | Category = Technology | Année 2017 |
|---|---|---|---|---|
| Total Sales | 2 297 200,86 | 725 457,82 | 836 154,03 | 733 215,26 |
| Total Profit | 286 397,02 | 108 418,45 | 145 454,95 | 93 439,27 |
| Profit Margin % | 12,47 % | 14,94 % | 17,40 % | 12,74 % |
| Total Orders | 5 009 | 1 611 | 1 544 | 1 687 |
| Total Customers | 793 | 686 | 687 | 693 |
| Quantity Sold | 37 873 | 12 266 | 6 939 | 12 476 |
| Avg Order Value | 458,61 | 450,32 | 541,55 | 434,63 |
| Avg Ship Days (ligne) | 3,96 | 3,93 | 3,92 | 3,91 |

Filtre combiné Region = West, Category = Furniture, année 2016 : CA 73 819,64 ; bénéfice 2 653,93 ; 153 commandes ; 141 clients.

Contrôles temporels (année sur l'axe ou en filtre) : Sales LY 2017 = 609 205,60 ; Sales YoY % 2017 = 20,36 % ; 2016 = 29,47 % ; 2015 = −2,83 % ; Sales YTD au 31/12/2017 = 733 215,26.
