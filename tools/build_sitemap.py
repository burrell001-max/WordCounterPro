#!/usr/bin/env python3
"""Regenerate sitemap.xml and the static hreflang block in every page head.

A page is listed once, at its canonical URL, with an xhtml:link alternate for
every language that actually has a pack for that page. ?lang= variants are
declared on the page and in the sitemap, which is what tells Google that the
translated versions are alternates rather than duplicates.

    python tools/build_sitemap.py
    python tools/build_sitemap.py --check   # exit 1 when the files are stale
"""

import argparse
import datetime
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 'https://burrell001-max.github.io/WordCounterPro/'
PAGES_DIR = os.path.join(ROOT, 'i18n', 'pages')
SKIP = {'footer-snippet.html', '404.html'}
TODAY = datetime.date.today().isoformat()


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
    langs = []
    for name in sorted(os.listdir(PAGES_DIR)) if os.path.isdir(PAGES_DIR) else []:
        match = re.fullmatch(re.escape(slug) + r'\.([a-z]{2})\.json', name)
        if match:
            langs.append(match.group(1))
    return sorted(langs)


def url_for(name, lang='en'):
    slug = 'index' if name == 'index.html' else name[:-5]
    path = BASE if name == 'index.html' else BASE + name
    if lang == 'en':
        return path
    return path + '?lang=' + lang


def build_sitemap():
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"',
             '        xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for name in page_names():
        slug = name[:-5]
        langs = available_languages(slug) or ['en']
        lines.append('  <url>')
        lines.append('    <loc>%s</loc>' % url_for(name))
        lines.append('    <lastmod>%s</lastmod>' % TODAY)
        lines.append('    <changefreq>monthly</changefreq>')
        lines.append('    <priority>%s</priority>' % ('1.0' if name == 'index.html' else '0.7'))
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
    source = read(os.path.join(ROOT, name))
    slug = name[:-5]
    langs = available_languages(slug)
    block = alternate_block(name, langs)
    # remove any existing alternate block, then insert after canonical
    source = re.sub(r'\n(?:  <link rel="alternate" hreflang="[^"]+" href="[^"]+">)+', '', source)
    canonical = re.search(r'  <link rel="canonical" href="([^"]+)">', source)
    if not canonical:
        return None
    if not langs:
        return source
    return source[:canonical.end()] + '\n' + block + source[canonical.end():]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()

    sitemap = build_sitemap()
    sitemap_path = os.path.join(ROOT, 'sitemap.xml')
    stale = []

    if args.check:
        current = read(sitemap_path) if os.path.exists(sitemap_path) else ''
        if current != sitemap:
            stale.append('sitemap.xml')
    else:
        write(sitemap_path, sitemap)

    for name in page_names() + ['404.html']:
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
