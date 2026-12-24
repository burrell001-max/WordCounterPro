#!/usr/bin/env python3
"""Regenerate sitemap.xml and the static hreflang block in every page head.

A page is listed once, at its canonical URL, with an xhtml:link alternate for
every language that actually has a pack for that page. ?lang= variants are
declared on the page and in the sitemap, which is what tells Google that the
translated versions are alternates rather than duplicates.

lastmod is the real date the page last changed: the later of its last git
commit and its file modification time. Pages that never changed in git fall
back to the file date, so the value is never invented.

    python tools/build_sitemap.py
    python tools/build_sitemap.py --check   # exit 1 when the files are stale
"""

import argparse
import datetime
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Canonical site origin. Change this one line, plus BASE in
# tools/build_indexes.py and tools/check_site.py, when the domain changes.
BASE = 'https://wordcounterpro.work/'
PAGES_DIR = os.path.join(ROOT, 'i18n', 'pages')
# Not pages: 404 is noindex, the footer is an include, and the google*.html
# file only proves site ownership to Search Console.
# Not pages: 404 is noindex, the footer is an include, and the google*.html
# file only proves site ownership to Search Console.
SKIP = {'footer-snippet.html', '404.html', 'google5f62a93b2eadaffd.html'}

TOOL_PAGES = {
    'keyword-density-analyzer.html',
    'readability-score-calculator.html',
    'syllable-counter.html',
    'manuscript-length-converter.html',
    'case-converter.html',
    'text-cleaner.html',
    'goal-tracker.html',
    'voice-proofreader.html',
}
HUB_PAGES = {'tools.html', 'blog.html'}
INFO_PAGES = {'about.html', 'contact.html'}
POLICY_PAGES = {'privacy.html', 'terms.html', 'sitemap.html'}


def read(path):
    with open(path, encoding='utf-8', newline='') as handle:
        return handle.read()


def write(path, text):
    with open(path, 'w', encoding='utf-8', newline='') as handle:
        handle.write(text)


def page_names():
    return [name for name in sorted(os.listdir(ROOT))
            if name.endswith('.html') and name not in SKIP]


def available_languages(slug):
    """Languages with a pack for this page, plus English as the original."""
    langs = ['en']
    for name in sorted(os.listdir(PAGES_DIR)) if os.path.isdir(PAGES_DIR) else []:
        match = re.fullmatch(re.escape(slug) + r'\.([a-z]{2})\.json', name)
        if match and match.group(1) not in langs:
            langs.append(match.group(1))
    return langs


def url_for(name, lang='en'):
    slug = 'index' if name == 'index.html' else name[:-5]
    path = BASE if name == 'index.html' else BASE + name
    if lang == 'en':
        return path
    return path + '?lang=' + lang


def git_date(name):
    """The date of the last commit that touched this page, if git knows it."""
    try:
        out = subprocess.run(['git', 'log', '-1', '--format=%cs', '--', name],
                             cwd=ROOT, capture_output=True, text=True)
    except OSError:
        return None
    value = out.stdout.strip()
    return value if re.fullmatch(r'\d{4}-\d{2}-\d{2}', value) else None


def uncommitted(name):
    """True when the page has edits that are not in git yet."""
    try:
        out = subprocess.run(['git', 'status', '--porcelain', '--', name],
                             cwd=ROOT, capture_output=True, text=True)
    except OSError:
        return False
    return bool(out.stdout.strip())


def last_modified(name):
    """Latest date the page is known to have changed.

    A clean file uses its last commit date, so a fresh clone keeps the same
    sitemap. A file with edits gets the later file date instead.
    """
    stamp = datetime.date.fromtimestamp(
        os.path.getmtime(os.path.join(ROOT, name))).isoformat()
    committed = git_date(name)
    if committed and not uncommitted(name):
        return committed
    return max(stamp, committed) if committed else stamp


def page_tier(name):
    """(priority, changefreq) for one page, by its role on the site."""
    if name == 'index.html':
        return '1.0', 'weekly'
    if name in HUB_PAGES:
        return '0.9', 'weekly'
    if name in TOOL_PAGES:
        return '0.8', 'monthly'
    if name in INFO_PAGES:
        return '0.5', 'monthly'
    if name in POLICY_PAGES:
        return '0.3', 'yearly'
    return '0.6', 'monthly'


def build_sitemap():
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"',
             '        xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for name in page_names():
        slug = name[:-5]
        langs = available_languages(slug)
        priority, changefreq = page_tier(name)
        lines.append('  <url>')
        lines.append('    <loc>%s</loc>' % url_for(name))
        lines.append('    <lastmod>%s</lastmod>' % last_modified(name))
        lines.append('    <changefreq>%s</changefreq>' % changefreq)
        lines.append('    <priority>%s</priority>' % priority)
        for lang in langs:
            lines.append('    <xhtml:link rel="alternate" hreflang="%s" href="%s"/>'
                         % (lang, url_for(name, lang)))
        lines.append('    <xhtml:link rel="alternate" hreflang="x-default" href="%s"/>' % url_for(name))
        lines.append('  </url>')
    lines.append('</urlset>')
    return '\n'.join(lines) + '\n'


def alternate_block(name, langs):
    out = []
    for lang in langs:
        out.append('  <link rel="alternate" hreflang="%s" href="%s">' % (lang, url_for(name, lang)))
    out.append('  <link rel="alternate" hreflang="x-default" href="%s">' % url_for(name))
    return '\n'.join(out)


def sync_head(name):
    """Return the page with a fresh hreflang block after its canonical link."""
    source = read(os.path.join(ROOT, name))
    newline = '\r\n' if '\r\n' in source else '\n'
    block = alternate_block(name, available_languages(name[:-5])).replace('\n', newline)
    alternate = re.compile(r'\s*<link rel="alternate" hreflang="[^"]+" href="[^"]*">\s*$')
    canonical = re.compile(r'\s*<link rel="canonical" href="[^"]*">\s*$')
    lines = []
    inserted = False
    for line in source.split(newline):
        if alternate.match(line):
            continue  # drop the old block, wherever it sits
        lines.append(line)
        if not inserted and canonical.match(line):
            lines.append(block)
            inserted = True
    if not inserted:
        return None
    return newline.join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()

    sitemap_path = os.path.join(ROOT, 'sitemap.xml')
    stale = []

    # Sync the page heads first: the dates below depend on the state of the
    # files after this run, not before it.
    # 404.html stays out: it is noindex and has no sitemap entry, so it
    # must not advertise language alternates either.
    for name in page_names():
        path = os.path.join(ROOT, name)
        source = read(path)
        updated = sync_head(name)
        if updated is None:
            if 'rel="canonical"' not in source:
                stale.append(name + ' (no canonical)')
            continue
        if updated != source:
            if args.check:
                stale.append(name)
            else:
                write(path, updated)

    sitemap = build_sitemap()
    if args.check:
        current = read(sitemap_path) if os.path.exists(sitemap_path) else ''
        if current != sitemap:
            stale.append('sitemap.xml')
    else:
        write(sitemap_path, sitemap)

    robots = os.path.join(ROOT, 'robots.txt')
    robots_text = ('User-agent: *\nAllow: /\n\n'
                   'Sitemap: %ssitemap.xml\n' % BASE)
    if args.check:
        if not os.path.exists(robots) or read(robots) != robots_text:
            stale.append('robots.txt')
    else:
        write(robots, robots_text)

    if stale:
        print('STALE: ' + ', '.join(stale))
        sys.exit(1)
    print('sitemap, alternates and robots.txt are up to date')


if __name__ == '__main__':
    main()
