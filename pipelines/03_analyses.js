// Étape 3 - Analyses métier exécutées dans MongoDB (agrégations sur sales_clean)
// Exécution : mongosh "$MONGODB_URI" --quiet --file pipelines/03_analyses.js > results/analyses.json
// Chaque résultat est aussi sauvegardé dans la collection superstore.analysis_results.
//
// Conventions :
//  - CA = somme(sales), bénéfice = somme(profit), marge = somme(profit) / somme(sales)
//  - commandes / clients = nombres DISTINCTS d'order_id / customer.id
//  - délai moyen principal = moyenne de ship_days PAR LIGNE de commande (pondéré par ligne)
//  - tendances calculées sur la date de COMMANDE (order_date)
//  - classements : $rank -> en cas d'égalité, même rang et rang suivant sauté (1,1,3)
const sdb = db.getSiblingDB(process.env.SUPERSTORE_DB || "superstore");
const S = sdb.sales_clean;
const r2 = (e) => ({ $round: [e, 2] });
const r4 = (e) => ({ $round: [e, 4] });
const safeDiv = (a, b) => ({ $cond: [{ $eq: [b, 0] }, null, { $divide: [a, b] }] });
const sums = { sales: { $sum: "$sales" }, profit: { $sum: "$profit" }, quantity: { $sum: "$quantity" },
               lines: { $sum: 1 } };
const fmt = { _id: 0, sales: r2("$sales"), profit: r2("$profit"), quantity: 1, lines: 1,
              margin: r4(safeDiv("$profit", "$sales")) };
const kpiPipeline = (match) => [
  ...(match ? [{ $match: match }] : []),
  { $group: { _id: null, ...sums, orders: { $addToSet: "$order_id" }, customers: { $addToSet: "$customer.id" },
              avg_ship_days_line: { $avg: "$ship_days" } } },
  { $project: { ...fmt, orders: { $size: "$orders" }, customers: { $size: "$customers" },
                avg_order_value: r2(safeDiv("$sales", { $size: "$orders" })),
                avg_ship_days_line: r4("$avg_ship_days_line") } }];
const topBy = (groupId, extra, field, dir, n) => [
  { $group: { _id: groupId, ...extra, ...sums } },
  { $setWindowFields: { sortBy: { [field]: dir }, output: { rank: { $rank: {} } } } },
  { $match: { rank: { $lte: n } } }, { $sort: { rank: 1, _id: 1 } },
  { $project: { _id: 0, rank: 1, key: "$_id", ...Object.fromEntries(Object.keys(extra).map((k) => [k, 1])),
                sales: r2("$sales"), profit: r2("$profit"), quantity: 1, lines: 1,
                margin: r4(safeDiv("$profit", "$sales")) } }];

const A = {};

// 1. KPI globaux (+ délai moyen au niveau commande, à titre de comparaison)
A.kpi_global = S.aggregate(kpiPipeline(null)).toArray()[0];
A.kpi_global.avg_ship_days_order = S.aggregate([
  { $group: { _id: "$order_id", d: { $avg: "$ship_days" } } },
  { $group: { _id: null, v: { $avg: "$d" } } }]).toArray()[0].v;
A.kpi_global.orders_with_several_ship_modes = S.aggregate([
  { $group: { _id: "$order_id", m: { $addToSet: "$ship_mode" }, d: { $addToSet: "$ship_days" } } },
  { $match: { $or: [{ "m.1": { $exists: true } }, { "d.1": { $exists: true } }] } }, { $count: "n" }]).toArray()[0]?.n || 0;

// 2. Tendance mensuelle + cumul annuel (YTD) + cumul total ($dateTrunc, $setWindowFields)
A.monthly = S.aggregate([
  { $group: { _id: { $dateTrunc: { date: "$order_date", unit: "month" } }, ...sums,
              orders: { $addToSet: "$order_id" } } },
  { $set: { year: { $year: "$_id" }, orders: { $size: "$orders" } } },
  { $setWindowFields: { partitionBy: "$year", sortBy: { _id: 1 }, output: {
      ytd_sales: { $sum: "$sales", window: { documents: ["unbounded", "current"] } },
      ytd_profit: { $sum: "$profit", window: { documents: ["unbounded", "current"] } } } } },
  { $setWindowFields: { sortBy: { _id: 1 }, output: {
      cumulative_sales: { $sum: "$sales", window: { documents: ["unbounded", "current"] } } } } },
  { $sort: { _id: 1 } },
  { $project: { _id: 0, month: { $dateToString: { date: "$_id", format: "%Y-%m" } }, year: 1,
      sales: r2("$sales"), profit: r2("$profit"), margin: r4(safeDiv("$profit", "$sales")), orders: 1,
      quantity: 1, ytd_sales: r2("$ytd_sales"), ytd_profit: r2("$ytd_profit"),
      cumulative_sales: r2("$cumulative_sales") } }]).toArray();

// 3. Évolution annuelle et croissance (valeur de l'année précédente avec $shift)
A.yearly = S.aggregate([
  { $group: { _id: { $year: "$order_date" }, ...sums, orders: { $addToSet: "$order_id" },
              customers: { $addToSet: "$customer.id" } } },
  { $setWindowFields: { sortBy: { _id: 1 }, output: {
      prev_sales: { $shift: { output: "$sales", by: -1 } },
      prev_profit: { $shift: { output: "$profit", by: -1 } } } } },
  { $sort: { _id: 1 } },
  { $project: { _id: 0, year: "$_id", sales: r2("$sales"), profit: r2("$profit"),
      margin: r4(safeDiv("$profit", "$sales")), orders: { $size: "$orders" }, customers: { $size: "$customers" },
      quantity: 1, prev_sales: r2("$prev_sales"),
      sales_growth: r4(safeDiv({ $subtract: ["$sales", "$prev_sales"] }, "$prev_sales")),
      profit_growth: r4(safeDiv({ $subtract: ["$profit", "$prev_profit"] }, "$prev_profit")) } }]).toArray();

// 4. Catégories et sous-catégories (équivalent ROLLUP : détail + sous-totaux + total)
A.by_category = S.aggregate([{ $group: { _id: "$product.category", ...sums } }, { $sort: { sales: -1 } },
  { $project: { category: "$_id", ...fmt } }]).toArray();
A.by_sub_category = S.aggregate([
  { $group: { _id: { c: "$product.category", s: "$product.sub_category" }, ...sums } },
  { $sort: { profit: -1 } },
  { $project: { category: "$_id.c", sub_category: "$_id.s", ...fmt,
                status: { $cond: [{ $lt: ["$profit", 0] }, "perte", "bénéfice"] } } }]).toArray();

// 5. Produits : classements par CA et par bénéfice, produits déficitaires (grain = Product ID)
const prodExtra = { name: { $first: "$product.name_canonical" }, category: { $first: "$product.category" },
                    sub_category: { $first: "$product.sub_category" } };
A.top_products_sales = S.aggregate(topBy("$product.id", prodExtra, "sales", -1, 10)).toArray();
A.top_products_profit = S.aggregate(topBy("$product.id", prodExtra, "profit", -1, 10)).toArray();
A.worst_products_profit = S.aggregate(topBy("$product.id", prodExtra, "profit", 1, 10)).toArray();
A.loss_products_summary = S.aggregate([
  { $group: { _id: "$product.id", profit: { $sum: "$profit" }, sales: { $sum: "$sales" } } },
  { $group: { _id: null, products: { $sum: 1 },
      loss_products: { $sum: { $cond: [{ $lt: ["$profit", 0] }, 1, 0] } },
      total_loss: { $sum: { $cond: [{ $lt: ["$profit", 0] }, "$profit", 0] } },
      sales_of_loss_products: { $sum: { $cond: [{ $lt: ["$profit", 0] }, "$sales", 0] } } } },
  { $project: { _id: 0, products: 1, loss_products: 1, total_loss: r2("$total_loss"),
      sales_of_loss_products: r2("$sales_of_loss_products") } }]).toArray()[0];
A.loss_products_by_sub_category = S.aggregate([
  { $group: { _id: { id: "$product.id", sub: "$product.sub_category" }, profit: { $sum: "$profit" } } },
  { $match: { profit: { $lt: 0 } } },
  { $group: { _id: "$_id.sub", loss_products: { $sum: 1 }, loss: { $sum: "$profit" } } },
  { $sort: { loss: 1 } }, { $project: { _id: 0, sub_category: "$_id", loss_products: 1, loss: r2("$loss") } }]).toArray();

// 6. Clients
const custExtra = { name: { $first: "$customer.name" }, segment: { $first: "$customer.segment" } };
A.top_customers_sales = S.aggregate(topBy("$customer.id", custExtra, "sales", -1, 10)).toArray();
A.top_customers_profit = S.aggregate(topBy("$customer.id", custExtra, "profit", -1, 10)).toArray();

// 7. Segments (global et par année)
A.by_segment = S.aggregate([
  { $group: { _id: "$customer.segment", ...sums, orders: { $addToSet: "$order_id" }, customers: { $addToSet: "$customer.id" } } },
  { $sort: { profit: -1 } },
  { $project: { segment: "$_id", ...fmt, orders: { $size: "$orders" }, customers: { $size: "$customers" },
      avg_order_value: r2(safeDiv("$sales", { $size: "$orders" })) } }]).toArray();
A.segment_by_year = S.aggregate([
  { $group: { _id: { s: "$customer.segment", y: { $year: "$order_date" } }, ...sums } },
  { $sort: { "_id.s": 1, "_id.y": 1 } },
  { $project: { segment: "$_id.s", year: "$_id.y", ...fmt } }]).toArray();

// 8. Géographie : régions, États (tous), 10 meilleurs et 10 pires États par bénéfice
A.by_region = S.aggregate([
  { $group: { _id: "$location.region", ...sums, orders: { $addToSet: "$order_id" } } }, { $sort: { sales: -1 } },
  { $project: { region: "$_id", ...fmt, orders: { $size: "$orders" } } }]).toArray();
const stExtra = { region: { $first: "$location.region" } };
A.by_state = S.aggregate([{ $group: { _id: "$location.state", ...stExtra, ...sums } }, { $sort: { profit: 1 } },
  { $project: { state: "$_id", region: 1, ...fmt } }]).toArray();
A.worst_states_profit = S.aggregate(topBy("$location.state", stExtra, "profit", 1, 10)).toArray();
A.best_states_profit = S.aggregate(topBy("$location.state", stExtra, "profit", -1, 10)).toArray();

// 9. Remises : tranches ($switch calculé au nettoyage), niveaux exacts, corrélation observée
A.by_discount_band = S.aggregate([
  { $group: { _id: { o: "$discount_band_order", b: "$discount_band" }, ...sums,
      loss_lines: { $sum: { $cond: [{ $lt: ["$profit", 0] }, 1, 0] } } } },
  { $sort: { "_id.o": 1 } },
  { $project: { band_order: "$_id.o", discount_band: "$_id.b", ...fmt,
      share_loss_lines: r4({ $divide: ["$loss_lines", "$lines"] }),
      avg_profit_per_line: r2({ $divide: ["$profit", "$lines"] }) } }]).toArray();
A.by_discount_level = S.aggregate([
  { $group: { _id: "$discount", ...sums, loss_lines: { $sum: { $cond: [{ $lt: ["$profit", 0] }, 1, 0] } } } },
  { $sort: { _id: 1 } },
  { $project: { discount: "$_id", ...fmt, share_loss_lines: r4({ $divide: ["$loss_lines", "$lines"] }) } }]).toArray();
const pearson = (x, y) => [
  { $group: { _id: null, n: { $sum: 1 }, sx: { $sum: x }, sy: { $sum: y },
      sxx: { $sum: { $multiply: [x, x] } }, syy: { $sum: { $multiply: [y, y] } }, sxy: { $sum: { $multiply: [x, y] } } } },
  { $project: { _id: 0, n: 1, r: r4({ $divide: [
      { $subtract: [{ $multiply: ["$n", "$sxy"] }, { $multiply: ["$sx", "$sy"] }] },
      { $sqrt: { $multiply: [
          { $subtract: [{ $multiply: ["$n", "$sxx"] }, { $multiply: ["$sx", "$sx"] }] },
          { $subtract: [{ $multiply: ["$n", "$syy"] }, { $multiply: ["$sy", "$sy"] }] }] } }] }) } }];
A.discount_profit_correlation = {
  note: "Coefficient de Pearson au grain ligne : association observée, pas une preuve de causalité.",
  discount_vs_profit: S.aggregate(pearson("$discount", "$profit")).toArray()[0],
  discount_vs_line_margin: S.aggregate(pearson("$discount", { $divide: ["$profit", "$sales"] })).toArray()[0] };
A.discount_band_by_category = S.aggregate([
  { $group: { _id: { c: "$product.category", o: "$discount_band_order", b: "$discount_band" }, ...sums } },
  { $sort: { "_id.c": 1, "_id.o": 1 } },
  { $project: { category: "$_id.c", discount_band: "$_id.b", ...fmt } }]).toArray();

// 10. Livraison : délai moyen par mode (ligne = indicateur principal ; commande = comparaison)
A.by_ship_mode = S.aggregate([
  { $group: { _id: { m: "$ship_mode", o: "$order_id" }, lines: { $sum: 1 }, days_sum: { $sum: "$ship_days" },
      sales: { $sum: "$sales" }, profit: { $sum: "$profit" }, mx: { $max: "$ship_days" }, mn: { $min: "$ship_days" } } },
  { $group: { _id: "$_id.m", lines: { $sum: "$lines" }, orders: { $sum: 1 }, days_sum: { $sum: "$days_sum" },
      avg_days_order: { $avg: { $divide: ["$days_sum", "$lines"] } }, sales: { $sum: "$sales" },
      profit: { $sum: "$profit" }, min_days: { $min: "$mn" }, max_days: { $max: "$mx" } } },
  { $project: { _id: 0, ship_mode: "$_id", lines: 1, orders: 1, min_days: 1, max_days: 1,
      avg_ship_days_line: r4({ $divide: ["$days_sum", "$lines"] }), avg_ship_days_order: r4("$avg_days_order"),
      sales: r2("$sales"), profit: r2("$profit") } },
  { $sort: { avg_ship_days_line: 1 } }]).toArray();

// 11. Tranches de contrôle (à comparer avec Power BI une fois les filtres appliqués)
A.control_slices = [
  { label: "Region = West", match: { "location.region": "West" } },
  { label: "Category = Technology", match: { "product.category": "Technology" } },
  { label: "Year = 2017", match: { order_date: { $gte: ISODate("2017-01-01"), $lt: ISODate("2018-01-01") } } },
  { label: "Region = West ET Category = Furniture ET Year = 2016", match: { "location.region": "West",
      "product.category": "Furniture", order_date: { $gte: ISODate("2016-01-01"), $lt: ISODate("2017-01-01") } } },
].map((s) => ({ label: s.label, ...S.aggregate(kpiPipeline(s.match)).toArray()[0] }));

// Sauvegarde dans MongoDB (une entrée par analyse, remplacée à chaque exécution) + historique
const runAt = new Date();
for (const [k, v] of Object.entries(A))
  sdb.analysis_results.replaceOne({ _id: k }, { _id: k, run_at: runAt, result: v }, { upsert: true });
sdb.load_runs.insertOne({ step: "analyses", at: runAt, analyses: Object.keys(A).length,
  kpi: A.kpi_global });
print(EJSON.stringify({ run_at: runAt, source_collection: `${sdb.getName()}.sales_clean`, ...A }, null, 2, { relaxed: true }));
