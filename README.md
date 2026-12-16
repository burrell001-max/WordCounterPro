# WordCounterPro

A free, private word counter and writing toolkit at
[wordcounterpro.work](https://wordcounterpro.work/).
Plain HTML, CSS and JavaScript: no build step, no backend, no database, no
accounts. Everything runs in the visitor's browser.

## Pages

- `index.html` — the word counter and character counter, with Details panel,
  goals, activity, Flow Score, keyword density, find and replace, text
  cleaning, case changes, voice tools, settings, print and download.
- Tool pages, each with its own copy, FAQ and structured data:
  `keyword-density-analyzer.html`, `readability-score-calculator.html`,
  `syllable-counter.html`, `manuscript-length-converter.html`,
  `case-converter.html`, `text-cleaner.html`, `goal-tracker.html`,
  `voice-proofreader.html`. `tools.html` is the hub.
- `blog.html` plus 19 `blog-*.html` / standalone article pages. The index is
  generated from the articles' own metadata, so it cannot drift.
- `about.html`, `contact.html`, `privacy.html`, `terms.html`, `sitemap.html`,
  `404.html`.

## Languages

English markup is the source; it is never rewritten in storage.

- `i18n/pages/<page>.<lang>.json` — translated regions, metadata and JSON-LD
  for one page in one language, fetched only when that page is opened with
  `?lang=xx`.
- `i18n/chrome.<lang>.json` — shared UI labels keyed by `data-i18n`.
- `assets/i18n-languages.js` — generated list of languages with a complete
  pack set; the switcher only offers those.
- `assets/i18n.js` — the runtime: reads `?lang=` then `localStorage`, sets
  `<html lang dir>` before paint, swaps `[data-i18n-region]` prose, updates
  title/description/Open Graph/canonical/hreflang/JSON-LD, translates labels
  and any text app.js writes after load, and carries the choice on internal
  links. Arabic switches the document to `dir="rtl"`.
- English is the x-default. Every page declares static `hreflang` alternates,
  and `sitemap.xml` repeats them as `xhtml:link` entries.

Languages: Spanish, French, German, Portuguese, Italian, Dutch, Japanese,
Korean, Arabic.

## Checks

Run from the repository root:

| Command | What it proves |
| --- | --- |
| `python tools/check_site.py` | No placeholder domains, no broken links or anchors, one `<h1>` per page, no heading jumps, JSON-LD parses, titles/descriptions in range, canonical on the live origin, every advertised language has a pack, sitemap matches the files on disk. |
| `python tools/check_descriptions.py` | Every page has a unique meta description of 120-160 characters, and `og:description` and `twitter:description` match it. Lists missing, short and long descriptions with counts. |
| `python tools/build_sitemap.py --check` | `sitemap.xml`, `robots.txt` and the static `hreflang` blocks are current. |
| `python tools/build_indexes.py --check` | `blog.html`, `tools.html` and `sitemap.html` match the pages and metadata on disk. |
| `python tools/normalize.py` | Adds the language scripts and region markers to any new page. Idempotent. |
| `python tools/i18n_build.py` | Rebuilds the packs, shared labels and `i18n-languages.js`. It translates through a public endpoint, caches every string in `tools/.i18n-cache.json`, and only sends new or changed text. `--lang fr` or `--page blog.html` narrows a run. |

After editing English anywhere, run `normalize.py` (new pages only), then
`i18n_build.py`, then `build_indexes.py` and `build_sitemap.py`.

`build_sitemap.py` dates each page from its last git commit, or from the file
date when the page has uncommitted edits. Run it once more after a commit so
the sitemap picks up the new commit dates, and commit the result if it changed.

## Deployment

GitHub Pages serves the repository root of `main` at the custom domain
`https://wordcounterpro.work/` (set in `CNAME`). That URL is the canonical
origin used by every canonical link, `og:url`, JSON-LD block and the sitemap.

If the domain changes, change `BASE` in `tools/build_sitemap.py`,
`tools/build_indexes.py` and `tools/check_site.py` (and `HOST` in
`tools/ping_indexnow.py`), update `CNAME`, then rerun them; `check_site.py`
fails until every canonical points at the new origin.

### IndexNow

`tools/ping_indexnow.py` submits URLs to `https://api.indexnow.org/indexnow`
using the public key file `310300c5b0d229086f55c8fe1d5d63f1.txt` at the
repository root, served at
`https://wordcounterpro.work/310300c5b0d229086f55c8fe1d5d63f1.txt`.
GitHub Pages serves the repository root, so the key file stays at the web
root after every deploy.

Run it by hand after a push:

```bash
python tools/ping_indexnow.py                     # every URL in sitemap.xml
python tools/ping_indexnow.py --dry-run           # print the payload only
python tools/ping_indexnow.py https://wordcounterpro.work/about.html
python tools/ping_indexnow.py --dry-run about.html tools.html
```

Without arguments it reads every `<loc>` in `sitemap.xml` and sends at most
10,000 URLs per POST. Extra arguments restrict the run to those URLs (full URLs
or paths on `wordcounterpro.work`). It prints the HTTP status for each request;
200 and 202 mean success, and any other status exits non-zero. The key is
public by design: the file proves you control the host.

Google does not participate in IndexNow. Submit the sitemap once in Google
Search Console and in Bing Webmaster Tools (Bing forwards IndexNow to Yahoo
and other participating engines), then let the sitemap and last-modified
dates do the rest.
### Search Console / Bing Webmaster Tools

1. Verify the property: `https://wordcounterpro.work/`.
   Both services accept the HTML file or DNS method; the
   `google5f62a93b2eadaffd.html` file at the root covers the HTML-file method.
2. Submit `https://wordcounterpro.work/sitemap.xml`.
3. Use URL inspection to request indexing for the home page and each new
   tool page.

## Advertising

`assets/site.js` holds the site configuration:

```js
window.SITE = {
  name: 'WordCounterPro',
  email: 'WordCounterPro@outlook.com',
  formEndpoint: '',
  adsenseClient: '',
  adSlots: { inarticle: '', sidebar: '' }
};
```

Ads do not load until `adsenseClient` is filled in. Ad units only render
inside `.adslot` containers, which reserve their height so the page does not
shift when an ad arrives, and which sit away from the editor controls. Put
the `ads.txt` line AdSense gives you into `ads.txt`, and set up a certified
consent management platform in AdSense for EEA, UK and Swiss visitors.
