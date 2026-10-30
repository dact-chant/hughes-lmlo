# LMLO research collection

This directory contains the Hugo website, the source-disk conversion pipeline, and FlexSearch tooling. The original `source-disks/` and `texts-disks/` trees are not Hugo content or static assets.

## Prerequisites

- Hugo (tested with 0.169.0)
- Python 3.11 or newer (CI uses 3.13)
- Node.js (tested with 26.5.1)

Install the pinned JavaScript dependency and generate the canonical source corpus once:

```sh
cd site
npm ci
npm run convert:source
```

Start a local server or build the static site:

```sh
npm run serve
npm run build
```

The site build publishes the converted manuscript records, name-index rows, and top-level units from both primary chant collections. Search indexes, manifests, the vendor module, and generated detail pages are written into ignored build-output paths under `site/`; `npm run prepare:site` rebuilds them from the canonical corpus.

## GitHub Pages

See [PUBLISHING.md](PUBLISHING.md) for the checked-in Actions workflow and setup.
Pushes/PRs validate; only a manual workflow run on `main` deploys. The recommended
workflow converts the original disks and builds the site in CI. Generated HTML
stays out of Git history.
`npm run build:pages` creates and audits `public-pages/` for the production URL
in `hugo.toml`; `npm run serve` and `npm run test:site` explicitly use localhost.

## Checks

```sh
npm run test:source
npm run test:site
npm run measure:search
```

`test:site` generates the full static corpus, checks known FlexSearch queries (including a notation-heavy query), enforces the approved compressed index budgets, builds Hugo, and checks direct detail pages and escaped source previews. It is not a substitute for browser/device accessibility, memory, and latency testing.

Search retains the CP437/control-byte baseline, adds documented reading terms and inherited manuscript country/town/library headings, and uses `Charset.Default` with forward tokenization. See `reports/phase2/FLEXSEARCH-PROBE.md` for the original probe and `reports/phase4/SEARCH-ASSET-SIZES.md` for current full-corpus index and metadata sizing. The approved aggregate index budget is **8 MB target / 10 MB hard cap**, using decimal MB of gzip data; no stricter per-collection cap applies. `data/search-budget.json` is the shared configuration for sizing tools. Metadata is measured separately. Internal collection-local numeric `searchId` values compact the postings; result metadata maps these to unchanged canonical IDs and URLs. Symbol-query behavior, actual host compression, browser accessibility, and memory/latency still need validation. The project owner confirmed email permission from PIMS to publish on 30 October 2026; final release/hosting approval remains separate. No open license or unrestricted reuse permission is inferred.

## Chant interpretation and integrated review

The site now publishes compact projections of `parse_chant_structure.py` and
`parse_chant_music.py` through `project_chant_pages.py`. The earlier
`parse_chant_records.py` is retained for historical comparison but is no longer
used to build pages. Header finals are interpreted; display octaves are explicitly
chosen; unresolved accidentals withhold previews rather than guessing pitches.
See the About page and `scripts/fixtures/CHANT-STRUCTURE.md` / `CHANT-MUSIC.md`.

After `npm run test:site`, generate the integrated coverage and page-size review:

```sh
python3 -B scripts/review_chant_pages.py
```

Review `reports/chant-revision-c/REVIEW.md` and the changed O-antiphon page at
`/records/humberts-antiphonal/humberts-antiphonal-ch-d-1-node-00300/`.
Manual browser/device checks and publication approval remain separate gates.

The follow-up accidental pass supports a labeled B-sign reading for restricted,
untransposed single-block/single-register cases, including the seven O antiphons.
Generate its source-position/pattern inventory with
`python3 -B scripts/review_accidentals.py`; see `reports/accidentals/REVIEW.md`.
Transposed, qualified, cross-block and ambiguous inline-duration cases remain
withheld rather than guessed.

## Manuscript catalogue review

`prepare:site` also generates `data/saints.json` for the source-derived saints and
feasts views at `/saints/` and `/saints/calendar/`. Explicit abbreviation expansions
appear at the top of name-index pages. Calendar codes link to date groups, which
link back to source entries; shared dates are not treated as unique saint IDs.

The manuscript projection separates shared library context, book descriptions,
later information sections and inventory entries. Documented reading aids retain
literal codes and source confidence; the unheaded reference block is not inferred
to be a manuscript.

After `npm run test:site`, regenerate the coverage and source-pinned samples:

```sh
python3 -B scripts/review_manuscripts.py
```

See `reports/manuscript-revision/REVIEW.md` for sample page URLs, handbook
references, unresolved interpretations and the remaining search-index headroom.
