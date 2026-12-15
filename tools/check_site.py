#!/usr/bin/env python3
"""Static checks for the published site.

    python tools/check_site.py

Exits non-zero and lists every problem it finds:

  * placeholder domains left in any file
  * internal links, anchors and assets that do not resolve
  * pages without exactly one <h1>, or with skipped heading levels
  * JSON-LD that does not parse
  * images without alt text
  * titles or descriptions outside a sensible length
  * pages missing a language pack that the switcher offers
  * pages without exactly one GoatCounter snippet just before </head>
  * sitemap entries that do not match the pages on disk
"""

import json
import os
import re
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES_DIR = os.path.join(ROOT, 'i18n', 'pages')
# Canonical site origin. Keep in step with tools/build_sitemap.py.
BASE = 'https://burrell001-max.github.io/WordCounterPro/'
# Not pages: the footer is an include, and the google*.html file only proves
# site ownership to Search Console.
SKIP = {'footer-snippet.html', 'google5f62a93b2eadaffd.html'}
# Analytics tag every published page must carry. Keep in step with the pages
# and with the HEAD template in tools/build_indexes.py.
GOATCOUNTER_SITE = 'https://wordcounterpro.goatcounter.com/count'
problems = []


def read(path):
    with open(path, encoding='utf-8', newline='') as handle:
        return handle.read()


def pages():
    return [n for n in sorted(os.listdir(ROOT)) if n.endswith('.html') and n not in SKIP]


def problem(where, message):
    problems.append('%s: %s' % (where, message))


def check_placeholders():
    for name in os.listdir(ROOT):
        if not name.endswith(('.html', '.js', '.xml', '.txt', '.md')):
            continue
        text = read(os.path.join(ROOT, name))
        # Every canonical, hreflang and JSON-LD URL must name the live origin.
        if 'YOURDOMAIN' in text or 'YOUR-DOMAIN' in text:
            problem(name, 'placeholder domain still present')


def resolve(name, href):
    """Return an existing target file for an internal href, or None."""
    if not href or href.startswith(('http://', 'https://', '//', 'mailto:', 'tel:', 'data:', 'javascript:', '#')):
        return None
    parsed = urllib.parse.urlsplit(href)
    path = urllib.parse.unquote(parsed.path)
    if not path:
        return None
    target = os.path.normpath(os.path.join(ROOT, path.lstrip('./')))
    if path.endswith('/'):
        target = os.path.join(target, 'index.html')
    return target


def check_links():
    anchor_cache = {}
    for name in pages():
        source = read(os.path.join(ROOT, name))
        ids = set(re.findall(r'\sid="([^"]+)"', source))
        anchor_cache[name] = ids
        for match in re.finditer(r'<(a|link|script|img|source)\b[^>]*>', source, re.I):
            tag = match.group()
            attr = 'href' if re.search(r'\b(href|src)=', tag) else 'src'
            found = re.search(r'\b(?:href|src)="([^"]*)"', tag)
            if not found:
                continue
            href = found.group(1).strip()
            if href.startswith(('http://', 'https://', '//', 'mailto:', 'tel:', 'data:', 'javascript:')):
                continue
            parsed = urllib.parse.urlsplit(href)
            if parsed.path:
                target = resolve(name, href)
                if target and not os.path.exists(target):
                    problem(name, 'broken link: %s' % href)
                    continue
                if target and parsed.fragment and target.endswith('.html'):
                    target_name = os.path.basename(target)
                    known = anchor_cache.get(target_name)
                    if known is None and os.path.exists(target):
                        known = set(re.findall(r'\sid="([^"]+)"', read(target)))
                    if known is not None and parsed.fragment not in known:
                        problem(name, 'missing anchor: %s' % href)
        for match in re.finditer(r'<img\b[^>]*>', source, re.I):
            if 'alt=' not in match.group().lower():
                problem(name, 'image without alt text')


def check_headings():
    for name in pages():
        source = read(os.path.join(ROOT, name))
        body = source.split('<body', 1)[-1]
        headings = re.findall(r'<h([1-6])\b', body, re.I)
        h1 = headings.count('1')
        if h1 != 1:
            problem(name, 'has %d <h1> elements (expected 1)' % h1)
        levels = [int(h) for h in headings]
        previous = 0
        for level in levels:
            if previous and level > previous + 1:
                problem(name, 'heading level jumps from h%d to h%d' % (previous, level))
                break
            previous = level


def check_jsonld():
    for name in pages():
        source = read(os.path.join(ROOT, name))
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', source, re.S):
            try:
                json.loads(block)
            except ValueError as error:
                problem(name, 'JSON-LD does not parse: %s' % error)


def check_meta():
    titles = {}
    descriptions = {}
    for name in pages():
        source = read(os.path.join(ROOT, name))
        title = re.search(r'<title>(.*?)</title>', source, re.S)
        description = re.search(r'<meta name="description" content="(.*?)"', source, re.S)
        og_description = re.search(r'<meta property="og:description" content="(.*?)"', source, re.S)
        twitter_description = re.search(r'<meta name="twitter:description" content="(.*?)"', source, re.S)
        canonical = re.search(r'<link rel="canonical" href="([^"]+)"', source)
        expected = BASE if name == 'index.html' else BASE + name
        if not canonical:
            problem(name, 'no canonical link')
        elif canonical.group(1) != expected:
            problem(name, 'canonical should be %s, found %s' % (expected, canonical.group(1)))
        if not title:
            problem(name, 'no <title>')
        else:
            value = title.group(1).strip()
            if not 15 <= len(value) <= 75:
                problem(name, 'title length %d outside 15-75' % len(value))
            if value in titles:
                problem(name, 'title duplicates %s' % titles[value])
            titles.setdefault(value, name)
        if not description:
            problem(name, 'no meta description')
        else:
            value = description.group(1).strip()
            if not 120 <= len(value) <= 160:
                problem(name, 'description length %d outside 120-160' % len(value))
            if value in descriptions:
                problem(name, 'description duplicates %s' % descriptions[value])
            descriptions.setdefault(value, name)
            for label, match in (('og:description', og_description),
                                 ('twitter:description', twitter_description)):
                if not match:
                    problem(name, 'no %s' % label)
                elif match.group(1).strip() != value:
                    problem(name, '%s does not match meta description' % label)


def check_packs():
    langs = []
    source = read(os.path.join(ROOT, 'i18n-languages.js')) if os.path.exists(os.path.join(ROOT, 'i18n-languages.js')) else ''
    match = re.search(r'\[(.*?)\]', source, re.S)
    if match:
        langs = re.findall(r'"([a-z]{2})"', match.group(1))
    langs = [code for code in langs if code != 'en']
    if not langs:
        return
    for name in pages():
        source = read(os.path.join(ROOT, name))
        regions = re.findall(r'data-i18n-region="([^"]+)"', source)
        if not regions:
            continue
        for lang in langs:
            path = os.path.join(PAGES_DIR, '%s.%s.json' % (name[:-5], lang))
            if not os.path.exists(path):
                problem(name, 'no %s language pack' % lang)
                break
            try:
                pack = json.loads(read(path))
            except ValueError:
                problem(name, 'pack %s does not parse' % lang)
                break
            have = {section['sel'] for section in pack.get('sections', [])}
            missing = [region for region in regions if region not in have]
            if missing:
                problem(name, 'pack %s is missing region(s): %s' % (lang, ', '.join(missing)))
                break


def check_analytics():
    for name in pages():
        source = read(os.path.join(ROOT, name))
        tags = list(re.finditer(r'<script\b[^>]*data-goatcounter=[^>]*>', source, re.I))
        if len(tags) != 1:
            problem(name, 'has %d GoatCounter snippets (expected 1)' % len(tags))
            continue
        tag = tags[0].group()
        if GOATCOUNTER_SITE not in tag:
            problem(name, 'GoatCounter snippet does not use %s' % GOATCOUNTER_SITE)
        head_end = source.find('</head>')
        if head_end == -1:
            problem(name, 'no </head> for the GoatCounter snippet')
        elif tags[0].start() > head_end:
            problem(name, 'GoatCounter snippet is not inside <head>')


def check_sitemap():
    path = os.path.join(ROOT, 'sitemap.xml')
    if not os.path.exists(path):
        problem('sitemap.xml', 'missing')
        return
    source = read(path)
    urls = re.findall(r'<loc>(.*?)</loc>', source)
    listed = set()
    for url in urls:
        tail = url.replace(BASE, '').split('?')[0]
        listed.add(tail or 'index.html')
    for name in pages():
        if name == '404.html':
            continue
        if name == 'sitemap.html' or name == 'index.html':
            if name not in listed and not (name == 'index.html' and '' in listed):
                problem('sitemap.xml', 'missing page: %s' % name)
            continue
        if name not in listed:
            problem('sitemap.xml', 'missing page: %s' % name)
    for entry in listed:
        if entry and not os.path.exists(os.path.join(ROOT, entry)):
            problem('sitemap.xml', 'entry has no file: %s' % entry)


def main():
    check_placeholders()
    check_links()
    check_headings()
    check_jsonld()
    check_meta()
    check_packs()
    check_analytics()
    check_sitemap()
    if problems:
        print('\n'.join(problems))
        print('\n%d problem(s)' % len(problems))
        sys.exit(1)
    print('all checks passed (%d pages)' % len(pages()))


if __name__ == '__main__':
    main()
