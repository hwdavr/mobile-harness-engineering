# Documentation website maintenance

The public documentation lives in `website/`. Existing `docs/`, rules and workflows remain the authoritative engineering records; public pages summarize them and link to source. Build artifacts belong in `site/` and are not committed.

## Local development

Use Python 3.12:

```sh
python -m venv .venv-docs
source .venv-docs/bin/activate
python -m pip install -r requirements-docs.txt
mkdocs serve
```

Before opening a PR, run:

```sh
mkdocs build --strict
python scripts/check-docs-site.py
```

## First deployment

1. In repository **Settings → Pages**, select **GitHub Actions** as the publishing source.
2. Merge the website PR or run the **Documentation** workflow from `main` in the Actions tab. The build validates every page; only main can deploy.
3. Confirm the site responds at https://hwdavr.github.io/mobile-harness-engineering/ and its sitemap at https://hwdavr.github.io/mobile-harness-engineering/sitemap.xml.
4. Add the website URL in the repository's About settings.
5. In Google Search Console, add a URL-prefix property for that exact site URL, verify ownership using a supported method, and submit `sitemap.xml`. Request indexing of the home page and core articles. Do not commit an invented verification token.
6. Verify URL Inspection reports the intended canonical and that indexing is allowed. Indexing and Google AI feature inclusion are not guaranteed.

MkDocs generates a sitemap and canonical link tags using `site_url`. Keep directory URLs stable. GitHub project Pages is hosted below a path; robots.txt directives only apply from the origin root, so this project does not publish a misleading path-level robots file.

## Article checklist

- Start with an explicit definition or answer to the question the reader is trying to solve.
- Use a unique front-matter title and description, one H1, clear H2 headings and meaningful internal links.
- Describe the actual implementation and link to source, verified examples or evidence; distinguish proposed experiments from measured results.
- Avoid keyword repetition or claims of guaranteed reliability.
- Register the page in `mkdocs.yml`, run both local checks, and verify the canonical path does not change unintentionally.

## Maintenance

Material for MkDocs is in maintenance mode, with upstream support scheduled to end 2027-05-05. See the [upstream changelog](https://squidfunk.github.io/mkdocs-material/changelog/). Review the [Zensical successor](https://zensical.org/) before that date. Keep Markdown pages portable, avoid unnecessary theme-specific plugins, and maintain stable URLs if migrating.

## Visual assets

The original comparison boards are supplied by the maintainer. Demo UI assets under `website/assets/ui/` are copied unchanged from the [demo README asset directory](https://github.com/hwdavr/mobile-harness-demo-app/tree/main/docs/assets/readme); see the page captions for context. Keep meaningful alt text and avoid treating screenshots alone as passing gate evidence.

Diagram sources live in `website-diagrams/`. To regenerate their PNGs after editing a source, install Graphviz and run from the repository root:

```sh
for f in website-diagrams/*.dot; do
  dot -Tpng "$f" -o "website/assets/diagrams/$(basename "$f" .dot).png"
done
```

The PNGs are committed so the documentation build needs no extra renderer or third-party JavaScript.
