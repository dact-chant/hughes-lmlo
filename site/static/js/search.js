const app = document.querySelector(".search-app")

if (app) {
  const form = document.querySelector("#search-form")
  const collectionSelect = document.querySelector("#collection-select")
  const queryInput = document.querySelector("#search-query")
  const kindFilter = document.querySelector("#kind-filter")
  const status = document.querySelector("#search-status")
  const resultsList = document.querySelector("#search-results")
  const siteRoot = new URL(app.dataset.siteRoot, window.location.href)
  const searchRoot = new URL("search/", siteRoot)
  const flexSearchUrl = new URL(app.dataset.flexsearchUrl, window.location.href)
  const loadedCollections = new Map()
  let manifestPromise
  let flexSearchPromise

  function setStatus(message) {
    status.textContent = message
  }

  function getManifest() {
    if (!manifestPromise) {
      manifestPromise = fetch(new URL("manifest.json", searchRoot)).then((response) => {
        if (!response.ok) throw new Error(`Search manifest request failed (${response.status}).`)
        return response.json()
      })
    }
    return manifestPromise
  }

  function getFlexSearch() {
    if (!flexSearchPromise) flexSearchPromise = import(flexSearchUrl.href)
    return flexSearchPromise
  }

  async function loadCollection(collectionInfo) {
    if (loadedCollections.has(collectionInfo.id)) return loadedCollections.get(collectionInfo.id)

    const loadPromise = (async () => {
      const [flexSearch, indexResponse, documentsResponse] = await Promise.all([
        getFlexSearch(),
        fetch(new URL(collectionInfo.indexUrl, searchRoot)),
        fetch(new URL(collectionInfo.documentsUrl, searchRoot)),
      ])
      if (!indexResponse.ok) throw new Error(`Index request failed (${indexResponse.status}).`)
      if (!documentsResponse.ok) throw new Error(`Record metadata request failed (${documentsResponse.status}).`)

      const [serializedIndex, documents] = await Promise.all([
        indexResponse.json(),
        documentsResponse.json(),
      ])
      const index = new flexSearch.Document({
        document: { id: "id", index: ["text"] },
        encoder: flexSearch.Charset.Default,
        tokenize: "forward",
      })
      for (const [key, value] of Object.entries(serializedIndex)) {
        await index.import(key, value)
      }
      return {
        index,
        records: new Map(documents.map((document) => [String(document.searchId), document])),
      }
    })()

    loadedCollections.set(collectionInfo.id, loadPromise)
    try {
      return await loadPromise
    } catch (error) {
      loadedCollections.delete(collectionInfo.id)
      throw error
    }
  }

  function renderResults(matches) {
    resultsList.replaceChildren()
    for (const record of matches) {
      const item = document.createElement("li")
      const article = document.createElement("article")
      article.className = "result-card"

      const heading = document.createElement("h2")
      const link = document.createElement("a")
      link.href = new URL(record.detailUrl, siteRoot).href
      link.textContent = record.title
      heading.append(link)

      const metadata = document.createElement("p")
      metadata.className = "result-meta"
      const source = `${record.source.member}, lines ${record.source.lineStart}–${record.source.lineEndExclusive - 1}`
      metadata.textContent = `${record.collectionLabel || record.collection} · ${record.kind} · ${source}`

      const snippet = document.createElement("p")
      snippet.className = "result-snippet"
      snippet.textContent = record.snippet

      article.append(heading, metadata, snippet)
      item.append(article)
      resultsList.append(item)
    }
  }

  async function runSearch() {
    const query = queryInput.value.trim()
    const collectionChoice = collectionSelect.value
    const kind = kindFilter.value
    if (!query) {
      setStatus("Enter one or more search terms.")
      queryInput.focus()
      return
    }

    form.querySelector("button[type=submit]").disabled = true
    resultsList.replaceChildren()
    setStatus("Loading the selected search index…")
    const params = new URLSearchParams()
    params.set("q", query)
    params.set("collection", collectionChoice)
    if (kind) params.set("kind", kind)
    window.history.replaceState(null, "", `${window.location.pathname}?${params.toString()}`)

    try {
      const manifest = await getManifest()
      const selected = collectionChoice === "all"
        ? manifest.collections
        : manifest.collections.filter((item) => item.id === collectionChoice)
      if (!selected.length) throw new Error("The selected collection is not present in the search manifest.")

      const loaded = await Promise.all(selected.map(async (info) => ({
        info,
        ...await loadCollection(info),
      })))
      setStatus("Searching…")
      const perCollection = await Promise.all(
        loaded.map(async ({ info, index, records }) => ({
          info,
          records,
          groups: await index.search(query, { limit: 50 }),
        })),
      )
      const matches = []
      const seen = new Set()
      for (const group of perCollection) {
        for (const resultGroup of group.groups) {
          for (const id of resultGroup.result) {
            const record = group.records.get(String(id))
            if (!record || (kind && record.kind !== kind)) continue
            if (seen.has(record.id)) continue
            seen.add(record.id)
            matches.push({ ...record, collectionLabel: group.info.label })
          }
        }
      }
      renderResults(matches.slice(0, 100))
      setStatus(matches.length
        ? `${matches.length} matching ${matches.length === 1 ? "record" : "records"}.`
        : "No matches. Try a broader term or another collection.")
    } catch (error) {
      console.error(error)
      setStatus(`Search could not be completed: ${error.message}`)
    } finally {
      form.querySelector("button[type=submit]").disabled = false
    }
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault()
    runSearch()
  })

  form.addEventListener("reset", () => {
    window.setTimeout(() => {
      resultsList.replaceChildren()
      setStatus("Choose a collection and enter a search term.")
      window.history.replaceState(null, "", window.location.pathname)
    }, 0)
  })

  const initialParams = new URLSearchParams(window.location.search)
  if (initialParams.has("q")) {
    queryInput.value = initialParams.get("q") || ""
    const requestedCollection = initialParams.get("collection")
    if (requestedCollection) collectionSelect.value = requestedCollection
    const requestedKind = initialParams.get("kind")
    if (requestedKind) kindFilter.value = requestedKind
    if (queryInput.value) runSearch()
  }
}
