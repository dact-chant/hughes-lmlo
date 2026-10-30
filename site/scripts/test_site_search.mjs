import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import path from "node:path"
import { fileURLToPath } from "node:url"
import { Charset, Document } from "flexsearch"

const scriptPath = fileURLToPath(import.meta.url)
const siteRoot = path.resolve(path.dirname(scriptPath), "..")
const searchRoot = path.join(siteRoot, "static", "search")
const manifest = JSON.parse(readFileSync(path.join(searchRoot, "manifest.json"), "utf8"))
assert.equal(manifest.prototype, false)
assert.equal(manifest.scope, "full")
assert.equal(manifest.collections.length, 4)

const allRecords = []
const counts = {
  "manuscript-sources": 2013,
  "manuscript-reference-index": 1424,
  "humberts-antiphonal": 248,
  "rhymed-offices": 70,
}
const queries = [
  ["manuscript-sources", "Bregenz", "manuscript-sources-mss-abcd-record-0001", "plain text"],
  ["manuscript-sources", "AGU", "manuscript-sources-mss-abcd-record-0002", "siglum/code"],
  ["manuscript-sources", "Graz", "manuscript-sources-mss-abcd-record-0003", "inherited town"],
  ["manuscript-sources", "Edinburgh University", "manuscript-sources-mss-h-z-record-0202", "inherited town and library"],
  ["manuscript-sources", "Advocates", "manuscript-sources-mss-h-z-record-0200", "inherited institution"],
  ["manuscript-sources", "secondary source", "manuscript-sources-mss-eclo-record-0122", "parsed provenance field"],
  ["manuscript-sources", "fifteenth century", "manuscript-sources-mss-eclo-record-0122", "parsed date expansion"],
  ["manuscript-sources", "liturgical book type", "manuscript-sources-mss-eclo-record-0122", "parsed metadata field"],
  ["manuscript-reference-index", "10000.martyrs", "manuscript-reference-index-mss-0000-row-0001", "name-index term"],
  ["humberts-antiphonal", "ecce nomen", "humberts-antiphonal-ch-d-1-node-00002", "chant text"],
  ["humberts-antiphonal", "0-01", "humberts-antiphonal-ch-d-1-node-00002", "notation-heavy query"],
  ["humberts-antiphonal", "O antiphons", "humberts-antiphonal-ch-d-1-node-00300", "readable occasion"],
  ["humberts-antiphonal", "Vespers mode 2", "humberts-antiphonal-ch-d-1-node-00300", "parsed service and mode"],
  ["humberts-antiphonal", "final pitch D", "humberts-antiphonal-ch-d-1-node-00300", "documented final"],
  ["humberts-antiphonal", "disponensque", "humberts-antiphonal-ch-d-1-node-00300", "reading-form variant"],
  ["rhymed-offices", "AD00", "rhymed-offices-ch-ro-a-node-00002", "office code"],
  ["manuscript-sources", "unheaded", "manuscript-sources-mss-p-record-0049", "preserved exception"],
]
let notationAcrossCollections = []

for (const collection of manifest.collections) {
  assert.equal(collection.documentCount, counts[collection.id])
  const serialized = JSON.parse(
    readFileSync(path.join(searchRoot, collection.indexUrl), "utf8"),
  )
  const documents = JSON.parse(
    readFileSync(path.join(searchRoot, collection.documentsUrl), "utf8"),
  )
  assert.equal(documents.length, collection.documentCount)
  const index = new Document({
    document: { id: "id", index: ["text"] },
    encoder: Charset.Default,
    tokenize: "forward",
  })
  for (const [key, value] of Object.entries(serialized)) await index.import(key, value)
  const recordMap = new Map(documents.map((document) => [String(document.searchId), document]))
  const canonicalRecords = new Map(documents.map((document) => [document.id, document]))
  assert.equal(recordMap.size, documents.length, "Collection-local search IDs must be unique")
  assert.ok(documents.every((record) => Number.isInteger(record.searchId) && record.searchId > 0))
  if (collection.id === "manuscript-sources") {
    assert.equal(
      canonicalRecords.get("manuscript-sources-mss-abcd-record-0096").title,
      "Sankt Florian, Augustiner-Chorherren Stift — MS. 384",
    )
    const groups = await index.search("Edinburgh", { limit: 10000 })
    const found = new Set(groups.flatMap((group) => group.result)
      .map((id) => recordMap.get(String(id))?.id))
    const expected = Array.from({ length: 9 }, (_, i) =>
      `manuscript-sources-mss-h-z-record-${String(199 + i).padStart(4, "0")}`)
    assert.deepEqual([...found].sort(), expected, "All nine Edinburgh records must be searchable")
    assert.equal(canonicalRecords.get("manuscript-sources-mss-h-z-record-0200").title,
      "Edinburgh, The Advocates Libr. {Nat'l Libr. Sc.} — MS. Adv.18.2.13B")
  }
  allRecords.push(...documents)
  for (const [targetCollection, query, expectedID, label] of queries.filter((item) => item[0] === collection.id)) {
    const groups = await index.search(query, { limit: 10000 })
    const results = groups.flatMap((group) => group.result).map((id) => recordMap.get(String(id)))
    assert.ok(results.some((record) => record?.id === expectedID), `${label}: ${query}`)
  }
  if (["humberts-antiphonal", "rhymed-offices"].includes(collection.id)) {
    const groups = await index.search("0-01", { limit: 10000 })
    notationAcrossCollections.push(
      ...groups.flatMap((group) => group.result).map((id) => recordMap.get(String(id))),
    )
  }
}

assert.ok(notationAcrossCollections.some((record) => record?.collection === "humberts-antiphonal"))
assert.ok(notationAcrossCollections.some((record) => record?.collection === "rhymed-offices"))
assert.equal(allRecords.length, 3755)
assert.ok(!allRecords.some((record) => [
  "manuscript-reference-index-mss-0000-row-1001",
  "manuscript-reference-index-mss-0000-row-1413",
].includes(record.id)), "Section headings must not appear as search results")
assert.ok(allRecords.some((record) => record.kind === "record-without-standard-head"))
assert.equal(
  allRecords.filter((record) => record.kind === "record-without-standard-head").length,
  1,
)
assert.ok(allRecords.every((record) => record.detailUrl.startsWith("records/")))
assert.ok(allRecords.every((record) => record.source.member && record.source.lineStart > 0))
assert.ok(allRecords.every((record) => record.snippet.length <= 180))

console.log(`Passed ${queries.length} full-corpus search queries and ${allRecords.length} record metadata checks.`)
