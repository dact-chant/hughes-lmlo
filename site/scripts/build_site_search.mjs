import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from "node:fs"
import { fileURLToPath } from "node:url"
import path from "node:path"
import { gzipSync } from "node:zlib"
import { Charset, Document } from "flexsearch"

const scriptPath = fileURLToPath(import.meta.url)
const siteRoot = path.resolve(path.dirname(scriptPath), "..")
const dataPath = path.join(siteRoot, "data", "phase4", "generated-search-documents.json")
const staticRoot = path.join(siteRoot, "static", "search")
const vendorRoot = path.join(siteRoot, "static", "vendor")
const reportRoot = path.join(siteRoot, "reports", "phase4")
const vendorSource = path.join(
  siteRoot,
  "node_modules",
  "flexsearch",
  "dist",
  "flexsearch.bundle.module.min.mjs",
)
const vendorTarget = path.join(vendorRoot, "flexsearch.bundle.module.min.mjs")
const { documents } = JSON.parse(readFileSync(dataPath, "utf8"))
const approvedIndexBudgetBytes = JSON.parse(readFileSync(path.join(siteRoot, "data", "search-budget.json"), "utf8"))
const grouped = Map.groupBy(documents, (document) => document.collection)
const collectionSizes = []

for (const [collection, collectionDocuments] of grouped) {
  const index = new Document({
    document: { id: "id", index: ["text"] },
    encoder: Charset.Default,
    tokenize: "forward",
  })
  for (const document of collectionDocuments) index.add({ ...document, id: document.searchId })

  const exported = {}
  await index.export((key, value) => {
    if (value !== undefined && value !== null) exported[key] = value
  })
  const outputPath = path.join(staticRoot, collection, "index.json")
  mkdirSync(path.dirname(outputPath), { recursive: true })
  const indexJson = JSON.stringify(exported)
  writeFileSync(outputPath, indexJson, "utf8")
  const metadataPath = path.join(staticRoot, collection, "documents.json")
  const metadataJson = readFileSync(metadataPath)
  const size = {
    collection,
    documentCount: collectionDocuments.length,
    indexJsonBytes: Buffer.byteLength(indexJson, "utf8"),
    indexGzipBytes: gzipSync(indexJson, { level: 9 }).byteLength,
    metadataJsonBytes: metadataJson.byteLength,
    metadataGzipBytes: gzipSync(metadataJson, { level: 9 }).byteLength,
  }
  size.searchAssetsJsonBytes = size.indexJsonBytes + size.metadataJsonBytes
  size.searchAssetsGzipBytes = size.indexGzipBytes + size.metadataGzipBytes
  collectionSizes.push(size)
  console.log(
    `Built ${collection} index (${size.documentCount} records, ${size.indexGzipBytes} bytes gzip).`,
  )
}

mkdirSync(vendorRoot, { recursive: true })
copyFileSync(vendorSource, vendorTarget)
console.log("Copied the pinned FlexSearch browser module.")

const totals = collectionSizes.reduce(
  (sum, item) => ({
    documentCount: sum.documentCount + item.documentCount,
    indexJsonBytes: sum.indexJsonBytes + item.indexJsonBytes,
    indexGzipBytes: sum.indexGzipBytes + item.indexGzipBytes,
    metadataJsonBytes: sum.metadataJsonBytes + item.metadataJsonBytes,
    metadataGzipBytes: sum.metadataGzipBytes + item.metadataGzipBytes,
    searchAssetsJsonBytes: sum.searchAssetsJsonBytes + item.searchAssetsJsonBytes,
    searchAssetsGzipBytes: sum.searchAssetsGzipBytes + item.searchAssetsGzipBytes,
  }),
  {
    documentCount: 0,
    indexJsonBytes: 0,
    indexGzipBytes: 0,
    metadataJsonBytes: 0,
    metadataGzipBytes: 0,
    searchAssetsJsonBytes: 0,
    searchAssetsGzipBytes: 0,
  },
)
const report = {
  schemaVersion: 1,
  scope: "full-corpus",
  flexsearchVersion: JSON.parse(
    readFileSync(path.join(siteRoot, "package-lock.json"), "utf8"),
  ).packages["node_modules/flexsearch"].version,
  approvedIndexBudgetBytes,
  collections: collectionSizes,
  totals,
}
mkdirSync(reportRoot, { recursive: true })
writeFileSync(
  path.join(reportRoot, "SEARCH-ASSET-SIZES.json"),
  `${JSON.stringify(report, null, 2)}\n`,
  "utf8",
)
const markdown = [
  "# Full-corpus search asset sizing",
  "",
  `FlexSearch **${report.flexsearchVersion}**; ${totals.documentCount.toLocaleString("en-US")} search records. Gzip sizes use level 9 and are estimates; the static host must enable HTTP compression.`,
  "",
  "| Collection | Records | Index JSON | Index gzip | Result metadata JSON | Metadata gzip | Search assets gzip* |",
  "|---|---:|---:|---:|---:|---:|---:|",
  ...collectionSizes.map(
    (item) =>
      `| \`${item.collection}\` | ${item.documentCount.toLocaleString("en-US")} | ${item.indexJsonBytes.toLocaleString("en-US")} | ${item.indexGzipBytes.toLocaleString("en-US")} | ${item.metadataJsonBytes.toLocaleString("en-US")} | ${item.metadataGzipBytes.toLocaleString("en-US")} | ${item.searchAssetsGzipBytes.toLocaleString("en-US")} |`,
  ),
  `| **Total** | **${totals.documentCount.toLocaleString("en-US")}** | **${totals.indexJsonBytes.toLocaleString("en-US")}** | **${totals.indexGzipBytes.toLocaleString("en-US")}** | **${totals.metadataJsonBytes.toLocaleString("en-US")}** | **${totals.metadataGzipBytes.toLocaleString("en-US")}** | **${totals.searchAssetsGzipBytes.toLocaleString("en-US")}** |`,
  "",
  `Approved aggregate index-only budget: **${approvedIndexBudgetBytes.aggregateTargetGzip.toLocaleString("en-US")} bytes target** and **${approvedIndexBudgetBytes.aggregateGzip.toLocaleString("en-US")} bytes hard cap** (decimal MB). No stricter per-collection cap applies. Current maximum index gzip: **${Math.max(...collectionSizes.map((item) => item.indexGzipBytes)).toLocaleString("en-US")} bytes**; aggregate: **${totals.indexGzipBytes.toLocaleString("en-US")} bytes**.`,
  "Collection-local numeric search IDs compact the exported postings. Result metadata maps them back to unchanged canonical IDs and record URLs.",
  `For context, separately compressed index plus result metadata totals **${totals.searchAssetsGzipBytes.toLocaleString("en-US")} bytes** across collections; the largest combined collection request is **${Math.max(...collectionSizes.map((item) => item.searchAssetsGzipBytes)).toLocaleString("en-US")} bytes**. These combined figures include result metadata, which is excluded from the approved index-only caps; the manifest and JavaScript runtime are also excluded.`,
  "",
  "*Search assets gzip is the sum of separately compressed index and result-metadata files; the manifest and JavaScript runtime are not included. Result metadata is fetched alongside an index but was excluded from the approved index-only budget. Browser memory, actual server compression, and request latency are not measured by this build.",
  "",
]
writeFileSync(path.join(reportRoot, "SEARCH-ASSET-SIZES.md"), markdown.join("\n"), "utf8")

const overBudget = collectionSizes.filter((item) => item.indexGzipBytes > report.approvedIndexBudgetBytes.perCollectionGzip)
if (overBudget.length || totals.indexGzipBytes > report.approvedIndexBudgetBytes.aggregateGzip) {
  throw new Error(
    `Full-corpus indexes exceed the approved gzip budget: ${JSON.stringify({ overBudget, totals })}`,
  )
}
console.log(
  `Full index gzip total ${totals.indexGzipBytes} bytes; metadata gzip total ${totals.metadataGzipBytes} bytes.`,
)
if (totals.indexGzipBytes > approvedIndexBudgetBytes.aggregateTargetGzip) {
  console.warn("Search indexes exceed the 8 MB target but remain within the 10 MB hard cap.")
}
