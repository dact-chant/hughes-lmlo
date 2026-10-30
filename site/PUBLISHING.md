# Publish LMLO on GitHub Pages

## Recommended approach

Build from source in GitHub Actions and upload **`site/public-pages/`** as the
Pages artifact. Keep generated HTML out of Git history.
The original disks are about 2.8 MB and the generated site is about 100 MB: the
conversion and Hugo build fit comfortably into an ordinary Actions job. Python
reads the ZIP members directly; it does not execute the DOS programs.

The workflow in `.github/workflows/pages.yml`:

1. Checks out source and installs locked npm dependencies, Python 3.13 and Hugo
   Extended 0.169.0. Node is pinned to the locally tested 26.5.1; actions are pinned
   by commit SHA and the Hugo download is checksum-verified.
2. Rebuilds the canonical corpus from the original source disks.
3. Runs source tests, search tests, index-budget checks and root-path HTML tests.
4. Builds a separate production artifact and audits its links, fragments,
   project-path handling, search metadata, fonts and source-file exclusions.
5. Uploads the static artifact. **Only a manual run on `main` deploys it.**

Pushes to `main` and pull requests run validation. Publication requires a manual
workflow run on `main`. The build
has read-only repository access. Only the manual deployment job receives Pages
write and OIDC permissions; no personal access token or deployment key is needed.

## One-time GitHub setup

The expected project-site address is:

**https://dact-chant.github.io/hughes-lmlo/**

1. Review and commit the website source, dependency lockfile and workflow to
   `main`, then push. Do not blindly stage pre-existing changes to the disk files.
   Generated HTML, indexes, dependencies and `public-pages/` are ignored.
2. In the repository's **Settings → Pages → Build and deployment**, select
   **GitHub Actions** as the source. Ensure Actions are enabled for the repository.
3. Optionally add a required reviewer to the **`github-pages` environment** and
   restrict its deployment branches to `main`.
4. Confirm the validation run passes. In **Actions → Validate and publish GitHub
   Pages → Run workflow**, select `main` and run it to publish. Approve the
   environment deployment if required.
5. Open the URL shown by the deployment and check Search (including Edinburgh),
   browse pagination, manuscript and chant pages, font rendering, saints/date
   links, and a direct URL after reloading. Check desktop and mobile layouts.

PIMS publication permission has been confirmed by the project owner. Contact
PIMS about reuse permission. The artifact contains the website's HTML, styles,
scripts, search assets and embedded font, including the source passage previews.
Original disks, canonical base64 data, reports, build tools and the permission
email stay outside the artifact. See About and `static/fonts/README.md` for credits.

## Local production build

From `site/`, with the documented Hugo, Node and Python prerequisites installed:

```sh
npm ci
npm run convert:source
npm run test:source
npm run test:site
npm run build:pages
```

The last command writes the audited artifact to **`site/public-pages/`**. The
development server can continue using `site/public/`. The audit
summary is written to `site/reports/publication/PAGES-BUILD.json`, outside the
publication artifact. These commands produce local files; publication is a
separate manual workflow step.

Local preview remains `npm run serve` at `http://localhost:1313/`. For an exact
project-path preview, mount `public-pages/` at `/hughes-lmlo/` on a local server.

## Custom domains or another repository

`hugo.toml` defaults to the project-site URL. A manual deployment reads the actual
URL configured in GitHub Pages, including a custom domain if one is configured.
Validation-only runs use the repository-derived project URL unless the repository
variable **`PAGES_BASE_URL`** overrides it. For a local production build:

```sh
npm run build:pages -- --base-url https://example.org/
```

This also accepts `PAGES_BASE_URL` as an environment variable. Use a public HTTPS
URL; root and project-subdirectory hosting are both audited. If setting a custom
domain, configure it and its DNS/HTTPS settings in GitHub Pages first. Use
`build:pages` to produce an artifact with the correct public URL.

## Updating and rollback

Push source changes, review the validation results and manually run the workflow
on `main` to release. Keep automatic publication disabled until the release
process is accepted. For rollback, use a reviewed revert commit on `main` and
manually publish that revision.

If a locally built-HTML deployment is later preferred, it can be added as a
separate artifact/branch workflow. Committing approximately 100 MB of changing
HTML on each release would make
the repository substantially larger and easier to publish out of sync with its
source.
