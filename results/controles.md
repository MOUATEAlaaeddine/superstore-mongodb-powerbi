# Contrôles d'exécution (2026-11-23T14:45:30+00:00)

Résultat : **25/25 contrôles OK**

| Contrôle | OK | Détail |
|---|---|---|
| CSV -> raw_sales : même nombre de lignes | ✅ | CSV 9994 / raw 9994 |
| raw = clean + rejets | ✅ | 9994 = 9994 + 0 |
| chaque rejet a au moins un motif | ✅ | 0 rejets |
| validateur $jsonSchema actif sur sales_clean | ✅ | validationLevel strict / action error |
| CA : CSV = clean + rejets | ✅ | CSV 2297200.8603 / clean 2297200.8603 / rejets 0.0000 |
| Bénéfice : CSV = clean | ✅ | CSV 286397.0217 / clean 286397.0217 |
| tableaux Excel Sales, Calendar, Export_Info présents | ✅ | ['Calendar', 'Export_Info', 'Sales'] |
| types Excel : dates | ✅ | datetime |
| types Excel : nombres | ✅ | {'Sales': 'float', 'Profit': 'float', 'Quantity': 'int', 'Discount': 'int', 'Ship Days': 'int'} |
| Postal Code : texte à 5 chiffres | ✅ | 449 codes commencent par 0 ; format '@' |
| Excel : lignes = sales_clean | ✅ | 9994 / 9994 |
| Excel : Row ID uniques et identiques à sales_clean | ✅ |  |
| Excel : somme Sales = MongoDB | ✅ | 2297200.8603 / 2297200.8603 |
| Excel : somme Profit = MongoDB | ✅ | 286397.0217 / 286397.0217 |
| Excel : somme Quantity = MongoDB | ✅ | 37873.0000 / 37873.0000 |
| Excel : commandes distinctes = MongoDB | ✅ | 5009 |
| Excel : clients distincts = MongoDB | ✅ | 793 |
| Calendar : dates continues et couvrant commandes/expéditions | ✅ | 2014-01-01 -> 2018-12-31 (1826 jours) |
| Export_Info cohérent | ✅ | 2026-11-23 14:45:23 |
| KPI globaux : pipeline MongoDB = recalcul sur l'export | ✅ | {'sales': 2297200.86, 'profit': 286397.02, 'margin': 0.1247, 'orders': 5009, 'customers': 793, 'lines': 9994, 'avg_ship_days_line': 3.9582} |
| KPI filtrés (Region = West) : MongoDB = export | ✅ | {'sales': 725457.82, 'profit': 108418.45, 'orders': 1611, 'customers': 686} |
| KPI filtrés (Category = Technology) : MongoDB = export | ✅ | {'sales': 836154.03, 'profit': 145454.95, 'orders': 1544, 'customers': 687} |
| KPI filtrés (Year = 2017) : MongoDB = export | ✅ | {'sales': 733215.26, 'profit': 93439.27, 'orders': 1687, 'customers': 693} |
| KPI filtrés (Region = West ET Category = Furniture ET Year = 2016) : MongoDB = export | ✅ | {'sales': 73819.64, 'profit': 2653.93, 'orders': 153, 'customers': 141} |
| CA annuel : MongoDB = export | ✅ | {2014: 484247.5, 2015: 470532.51, 2016: 609205.6, 2017: 733215.26} |
