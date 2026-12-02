// Étape 2 - Nettoyage dans MongoDB : raw_sales -> sales_clean (+ sales_rejects)
// Exécution : mongosh "$MONGODB_URI" --quiet --file pipelines/02_clean.js
// Réexécutable : sales_clean et sales_rejects sont reconstruites à chaque exécution.
const sdb = db.getSiblingDB(process.env.SUPERSTORE_DB || "superstore");

// ---------- expressions utilitaires ----------
const T = (f) => ({ $trim: { input: { $ifNull: [`$${f}`, ""] } } });          // texte nettoyé
const toNum = (f, to) => ({ $convert: { input: f, to, onError: null, onNull: null } });
const blank = (e) => ({ $eq: [e, ""] });

// Date "M/D/YYYY" -> Date (UTC minuit). null si format ou date de calendrier invalide
// (ex. 2/30/2016 serait reporté au 1er mars par $dateFromParts : on le détecte).
function parseMDY(expr) {
  return {
    $let: { vars: { p: { $split: [expr, "/"] } }, in: {
      $cond: [{ $ne: [{ $size: "$$p" }, 3] }, null, {
        $let: { vars: {
            m: toNum({ $arrayElemAt: ["$$p", 0] }, "int"),
            d: toNum({ $arrayElemAt: ["$$p", 1] }, "int"),
            y: toNum({ $arrayElemAt: ["$$p", 2] }, "int") },
          in: { $cond: [{ $and: [
                { $ne: ["$$m", null] }, { $ne: ["$$d", null] }, { $ne: ["$$y", null] },
                { $gte: ["$$m", 1] }, { $lte: ["$$m", 12] }, { $gte: ["$$d", 1] }, { $lte: ["$$d", 31] },
                { $gte: ["$$y", 1900] }, { $lte: ["$$y", 2100] }] },
              { $let: { vars: { dt: { $dateFromParts: { year: "$$y", month: "$$m", day: "$$d" } } },
                  in: { $cond: [{ $eq: [{ $dayOfMonth: "$$dt" }, "$$d"] }, "$$dt", null] } } },
              null] } } }] } }
  };
}
const reason = (cond, label) => ({ $cond: [cond, [label], []] });

const TEXT_FIELDS = { order_id: "Order ID", ship_mode: "Ship Mode", customer_id: "Customer ID",
  customer_name: "Customer Name", segment: "Segment", country: "Country", city: "City",
  state: "State", postal_raw: "Postal Code", region: "Region", product_id: "Product ID",
  category: "Category", sub_category: "Sub-Category", product_name: "Product Name" };
const REQUIRED = ["order_id", "ship_mode", "customer_id", "customer_name", "segment", "country",
  "city", "state", "region", "product_id", "category", "sub_category", "product_name"];

const t = {}; for (const [k, f] of Object.entries(TEXT_FIELDS)) t[k] = T(f);

// ---------- passe 1 : typage + motifs de rejet -> _clean_work ----------
sdb.getCollection("_clean_work").drop();
sdb.raw_sales.aggregate([
  { $set: { t: t, s: { row_id: T("Row ID"), order_date: T("Order Date"), ship_date: T("Ship Date"),
      sales: T("Sales"), quantity: T("Quantity"), discount: T("Discount"), profit: T("Profit") } } },
  { $set: {
      row_id: toNum("$s.row_id", "int"),
      order_date: parseMDY("$s.order_date"),
      ship_date: parseMDY("$s.ship_date"),
      sales: toNum("$s.sales", "double"),
      quantity: toNum("$s.quantity", "int"),
      discount: toNum("$s.discount", "double"),
      profit: toNum("$s.profit", "double"),
      // Code postal : chiffres uniquement, complété à gauche par des zéros jusqu'à 5 caractères
      postal_ok: { $regexMatch: { input: "$t.postal_raw", regex: /^[0-9]{1,5}$/ } } } },
  { $set: { postal_code: { $cond: ["$postal_ok",
      { $let: { vars: { s: { $concat: ["00000", "$t.postal_raw"] } },
          in: { $substrCP: ["$$s", { $subtract: [{ $strLenCP: "$$s" }, 5] }, 5] } } }, null] } } },
  { $set: { reasons: { $concatArrays: [
      reason({ $eq: ["$row_id", null] }, "row_id_invalide"),
      ...REQUIRED.map((k) => reason(blank(`$t.${k}`), `${k}_manquant`)),
      reason({ $eq: ["$order_date", null] }, "order_date_invalide"),
      reason({ $eq: ["$ship_date", null] }, "ship_date_invalide"),
      reason({ $and: [{ $ne: ["$order_date", null] }, { $ne: ["$ship_date", null] },
                      { $lt: ["$ship_date", "$order_date"] }] }, "ship_date_avant_order_date"),
      reason({ $eq: ["$sales", null] }, "sales_non_numerique"),
      reason({ $and: [{ $ne: ["$sales", null] }, { $lte: ["$sales", 0] }] }, "sales_non_positif"),
      reason({ $or: [{ $eq: ["$quantity", null] }, { $lte: ["$quantity", 0] }] }, "quantity_invalide"),
      reason({ $eq: ["$discount", null] }, "discount_non_numerique"),
      reason({ $and: [{ $ne: ["$discount", null] },
                      { $or: [{ $lt: ["$discount", 0] }, { $gt: ["$discount", 1] }] }] }, "discount_hors_0_1"),
      reason({ $eq: ["$profit", null] }, "profit_non_numerique"),
      reason({ $and: [{ $not: ["$postal_ok"] }, { $ne: ["$t.postal_raw", ""] }] }, "postal_code_invalide"),
  ] } } },
  // Row ID en double : la 1re occurrence (ordre du fichier) est gardée, les suivantes rejetées
  { $setWindowFields: { partitionBy: "$row_id", sortBy: { _id: 1 },
      output: { rid_rank: { $documentNumber: {} } } } },
  { $set: { reasons: { $concatArrays: ["$reasons",
      reason({ $and: [{ $ne: ["$row_id", null] }, { $gt: ["$rid_rank", 1] }] }, "row_id_duplique")] } } },
  // Doublons exacts (toutes colonnes métier identiques sauf Row ID) : signalés, PAS supprimés
  { $setWindowFields: { partitionBy: { o: "$t.order_id", p: "$t.product_id", c: "$t.customer_id",
        od: "$s.order_date", sd: "$s.ship_date", sm: "$t.ship_mode", pc: "$t.postal_raw", ci: "$t.city",
        sa: "$s.sales", q: "$s.quantity", di: "$s.discount", pr: "$s.profit", pn: "$t.product_name" },
      sortBy: { _id: 1 }, output: { dup_size: { $count: {} } } } },
  { $out: "_clean_work" }
]);

// ---------- passe 2 : collection validée sales_clean ----------
sdb.sales_clean.drop();
sdb.createCollection("sales_clean", { validationLevel: "strict", validationAction: "error",
  validator: { $jsonSchema: {
    bsonType: "object",
    required: ["row_id", "order_id", "order_date", "ship_date", "ship_days", "ship_mode", "customer",
               "product", "location", "sales", "quantity", "discount", "profit", "discount_band"],
    properties: {
      row_id: { bsonType: "int", minimum: 1 },
      order_id: { bsonType: "string", minLength: 1 },
      order_date: { bsonType: "date" }, ship_date: { bsonType: "date" },
      ship_days: { bsonType: "int", minimum: 0 },
      ship_mode: { bsonType: "string", minLength: 1 },
      customer: { bsonType: "object", required: ["id", "name", "segment"] },
      product: { bsonType: "object", required: ["id", "name", "category", "sub_category"] },
      location: { bsonType: "object", required: ["country", "region", "state", "city", "postal_code"],
        properties: { postal_code: { bsonType: ["string", "null"], pattern: "^[0-9]{5}$" } } },
      sales: { bsonType: "double", exclusiveMinimum: true, minimum: 0 },
      quantity: { bsonType: "int", minimum: 1 },
      discount: { bsonType: "double", minimum: 0, maximum: 1 },
      profit: { bsonType: "double" },
      discount_band: { bsonType: "string" }, discount_band_order: { bsonType: "int" }
    } } } });

sdb.getCollection("_clean_work").aggregate([
  { $match: { reasons: { $size: 0 } } },
  { $project: {
      _id: "$row_id", row_id: 1, order_id: "$t.order_id", order_date: 1, ship_date: 1,
      ship_mode: "$t.ship_mode",
      ship_days: { $toInt: { $dateDiff: { startDate: "$order_date", endDate: "$ship_date", unit: "day" } } },
      customer: { id: "$t.customer_id", name: "$t.customer_name", segment: "$t.segment" },
      location: { country: "$t.country", region: "$t.region", state: "$t.state", city: "$t.city",
                  postal_code: "$postal_code" },
      product: { id: "$t.product_id", name: "$t.product_name", category: "$t.category",
                 sub_category: "$t.sub_category" },
      sales: 1, quantity: 1, discount: 1, profit: 1,
      discount_band: { $switch: { branches: [
          { case: { $eq: ["$discount", 0] }, then: "0 %" },
          { case: { $lte: ["$discount", 0.2] }, then: "1-20 %" },
          { case: { $lte: ["$discount", 0.4] }, then: "21-40 %" }], default: "> 40 %" } },
      discount_band_order: { $switch: { branches: [
          { case: { $eq: ["$discount", 0] }, then: 1 },
          { case: { $lte: ["$discount", 0.2] }, then: 2 },
          { case: { $lte: ["$discount", 0.4] }, then: 3 }], default: 4 } },
      quality: { exact_duplicate_group_size: "$dup_size",
                 postal_code_padded: { $ne: ["$t.postal_raw", "$postal_code"] },
                 postal_code_missing: { $eq: ["$postal_code", null] } },
      source_line: "$_id" } },
  { $merge: { into: "sales_clean", on: "_id", whenMatched: "fail", whenNotMatched: "insert" } }
]);

// Rejets motivés (document brut conservé tel quel)
sdb.getCollection("_clean_work").aggregate([
  { $match: { "reasons.0": { $exists: true } } },
  { $lookup: { from: "raw_sales", localField: "_id", foreignField: "_id", as: "raw" } },
  { $project: { _id: 1, source_line: "$_id", reasons: 1, raw: { $first: "$raw" } } },
  { $out: "sales_rejects" }
]);
if (!sdb.getCollectionNames().includes("sales_rejects")) sdb.createCollection("sales_rejects");

// ---------- passe 3 : référentiel produit (incohérences Product ID -> plusieurs noms) ----------
// Règle déterministe : nom canonique = nom le plus fréquent pour l'ID ; égalité -> ordre alphabétique.
sdb.products_ref.drop();
sdb.sales_clean.aggregate([
  { $group: { _id: { id: "$product.id", name: "$product.name" }, lines: { $sum: 1 },
              cats: { $addToSet: "$product.category" }, subs: { $addToSet: "$product.sub_category" } } },
  { $sort: { "_id.id": 1, lines: -1, "_id.name": 1 } },
  { $group: { _id: "$_id.id", name_canonical: { $first: "$_id.name" },
              names: { $push: { name: "$_id.name", lines: "$lines" } },
              categories: { $addToSet: { $first: "$cats" } }, sub_categories: { $addToSet: { $first: "$subs" } } } },
  { $set: { name_count: { $size: "$names" }, category_count: { $size: "$categories" } } },
  { $out: "products_ref" }
]);
sdb.sales_clean.aggregate([
  { $lookup: { from: "products_ref", localField: "product.id", foreignField: "_id", as: "ref" } },
  // $merge fusionne au 1er niveau : on reconstruit l'objet product complet
  { $project: { product: { $mergeObjects: ["$product", { name_canonical: { $first: "$ref.name_canonical" } }] } } },
  { $merge: { into: "sales_clean", on: "_id", whenMatched: "merge", whenNotMatched: "fail" } }
]);

// ---------- index utiles aux analyses et à l'export ----------
sdb.sales_clean.createIndexes([
  { order_date: 1 }, { order_id: 1 }, { "customer.id": 1 }, { "product.id": 1 },
  { "product.category": 1, "product.sub_category": 1 }, { "location.region": 1, "location.state": 1 },
  { ship_mode: 1 }, { discount_band_order: 1 }]);
sdb.sales_rejects.createIndex({ reasons: 1 });

// ---------- audit qualité (affiché en JSON) ----------
const rawFields = ["Row ID", "Order ID", "Order Date", "Ship Date", "Ship Mode", "Customer ID",
  "Customer Name", "Segment", "Country", "City", "State", "Postal Code", "Region", "Product ID",
  "Category", "Sub-Category", "Product Name", "Sales", "Quantity", "Discount", "Profit"];
const missingRaw = {};
const g = {}; rawFields.forEach((f, i) => g["f" + i] = { $sum: { $cond: [blank(T(f)), 1, 0] } });
const mr = sdb.raw_sales.aggregate([{ $group: { _id: null, ...g } }]).toArray()[0];
rawFields.forEach((f, i) => missingRaw[f] = mr["f" + i]);

const one = (coll, p) => (sdb[coll].aggregate(p).toArray()[0] || {});
const audit = {
  generated_at: new Date(),
  raw_rows: sdb.raw_sales.countDocuments(),
  clean_rows: sdb.sales_clean.countDocuments(),
  rejected_rows: sdb.sales_rejects.countDocuments(),
  reject_reasons: sdb.sales_rejects.aggregate([{ $unwind: "$reasons" },
    { $group: { _id: "$reasons", n: { $sum: 1 } } }, { $sort: { n: -1 } }]).toArray(),
  missing_values_raw: missingRaw,
  duplicate_row_ids_raw: one("raw_sales", [{ $group: { _id: { $trim: { input: "$Row ID" } }, n: { $sum: 1 } } },
    { $match: { n: { $gt: 1 } } }, { $count: "n" }]).n || 0,
  exact_duplicates: {
    groups: one("sales_clean", [{ $match: { "quality.exact_duplicate_group_size": { $gt: 1 } } },
      { $group: { _id: { o: "$order_id", p: "$product.id", s: "$sales", q: "$quantity" } } }, { $count: "n" }]).n || 0,
    lines: sdb.sales_clean.countDocuments({ "quality.exact_duplicate_group_size": { $gt: 1 } }),
    details: sdb.sales_clean.find({ "quality.exact_duplicate_group_size": { $gt: 1 } },
      { _id: 0, row_id: 1, order_id: 1, "product.id": 1, sales: 1, quantity: 1, profit: 1 }).sort({ row_id: 1 }).toArray(),
    rule: "conservées : Row ID distincts, une ligne de commande peut légitimement se répéter ; signalées dans quality.exact_duplicate_group_size" },
  product_ids_multiple_names: sdb.products_ref.countDocuments({ name_count: { $gt: 1 } }),
  product_ids_multiple_categories: sdb.products_ref.countDocuments({ category_count: { $gt: 1 } }),
  product_name_examples: sdb.products_ref.find({ name_count: { $gt: 1 } }, { names: 1, name_canonical: 1 })
    .sort({ _id: 1 }).limit(3).toArray(),
  product_names_multiple_ids: one("sales_clean", [{ $group: { _id: "$product.name", ids: { $addToSet: "$product.id" } } },
    { $match: { "ids.1": { $exists: true } } }, { $count: "n" }]).n || 0,
  customer_ids_multiple_names_or_segments: one("sales_clean", [{ $group: { _id: "$customer.id",
      n: { $addToSet: "$customer.name" }, s: { $addToSet: "$customer.segment" } } },
    { $match: { $or: [{ "n.1": { $exists: true } }, { "s.1": { $exists: true } }] } }, { $count: "n" }]).n || 0,
  orders_multiple_customers_or_dates: one("sales_clean", [{ $group: { _id: "$order_id",
      c: { $addToSet: "$customer.id" }, d: { $addToSet: "$order_date" } } },
    { $match: { $or: [{ "c.1": { $exists: true } }, { "d.1": { $exists: true } }] } }, { $count: "n" }]).n || 0,
  postal_codes_padded: sdb.sales_clean.countDocuments({ "quality.postal_code_padded": true }),
  postal_codes_padded_states: sdb.sales_clean.distinct("location.state", { "quality.postal_code_padded": true }),
  postal_codes_missing: sdb.sales_clean.countDocuments({ "quality.postal_code_missing": true }),
  negative_profit_lines: sdb.sales_clean.countDocuments({ profit: { $lt: 0 } }),
  zero_profit_lines: sdb.sales_clean.countDocuments({ profit: 0 }),
  profit_greater_than_sales_lines: sdb.sales_clean.countDocuments({ $expr: { $gt: ["$profit", "$sales"] } }),
  distinct_discounts: sdb.sales_clean.distinct("discount").sort((a, b) => a - b),
  period: one("sales_clean", [{ $group: { _id: null, min_order: { $min: "$order_date" }, max_order: { $max: "$order_date" },
      min_ship: { $min: "$ship_date" }, max_ship: { $max: "$ship_date" } } }]),
  ship_days: one("sales_clean", [{ $group: { _id: null, min: { $min: "$ship_days" }, max: { $max: "$ship_days" },
      avg: { $avg: "$ship_days" } } }]),
  distinct_values: { ship_mode: sdb.sales_clean.distinct("ship_mode"), segment: sdb.sales_clean.distinct("customer.segment"),
    region: sdb.sales_clean.distinct("location.region"), country: sdb.sales_clean.distinct("location.country"),
    category: sdb.sales_clean.distinct("product.category"),
    states: sdb.sales_clean.distinct("location.state").length, cities: sdb.sales_clean.distinct("location.city").length,
    sub_categories: sdb.sales_clean.distinct("product.sub_category").length,
    product_ids: sdb.sales_clean.distinct("product.id").length, customers: sdb.sales_clean.distinct("customer.id").length,
    orders: sdb.sales_clean.distinct("order_id").length },
  indexes_sales_clean: sdb.sales_clean.getIndexes().map((i) => i.name),
};
sdb.getCollection("_clean_work").drop();
sdb.load_runs.insertOne({ step: "clean", at: audit.generated_at, raw_rows: audit.raw_rows,
  clean_rows: audit.clean_rows, rejected_rows: audit.rejected_rows });
if (audit.raw_rows !== audit.clean_rows + audit.rejected_rows) throw new Error("Réconciliation brut/propre/rejets KO");
print(EJSON.stringify(audit, null, 2, { relaxed: true }));
