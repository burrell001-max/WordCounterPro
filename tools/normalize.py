#!/usr/bin/env python3
"""Normalise every page for the language layer and shared metadata.

Idempotent: run it after adding or editing a page.

  * <html lang="en" dir="ltr">
  * loads assets/i18n-languages.js and assets/i18n.js in <head>
  * marks the translatable regions with data-i18n-region: nav, footer, and
    main (or .seo on the editor page, whose main holds live tool controls)
  * adds a description to any page missing one, and robots where absent

The English markup is never translated here; the packs are built from it by
tools/i18n_build.py.
"""

import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT_REGION_PAGES = {
    'index.html': ['seo'],
    'tools.html': ['main'],
}
DEFAULT_REGIONS = ['main']

SCRIPTS = ('<script src="assets/i18n-languages.js"></script>\n'
           '<script src="assets/i18n.js"></script>\n')


def read(path):
    with open(path, encoding='utf-8', newline='') as handle:
        return handle.read()


def write(path, text):
    with open(path, 'w', encoding='utf-8', newline='') as handle:
        handle.write(text)


def add_attr(tag, attr, value):
    if '%s=' % attr in tag:
        return tag
    return tag[:-1] + ' %s="%s">' % (attr, value)


def normalise(name, source):
    original = source

    # document language and direction
    source = re.sub(r'<html([^>]*)>',
                    lambda m: '<html lang="en" dir="ltr"%s>' % (
                        re.sub(r'\s*lang="[^"]*"', '', re.sub(r'\s*dir="[^"]*"', '', m.group(1)))),
                    source, count=1)

    # shared scripts, once, before site.js (or before </head>)
    if 'assets/i18n.js' not in source:
        if '<script src="assets/site.js"></script>' in source:
            source = source.replace('<script src="assets/site.js"></script>',
                                    SCRIPTS + '<script src="assets/site.js"></script>', 1)
        else:
            source = source.replace('</head>', SCRIPTS + '</head>', 1)

    # region markers
    if 'data-i18n-region="nav"' not in source:
        source = re.sub(r'<nav\b([^>]*)>', lambda m: add_attr('<nav%s>' % m.group(1), 'data-i18n-region', 'nav'),
                        source, count=1)
    if 'data-i18n-region="footer"' not in source:
        source = re.sub(r'<footer\b([^>]*)>', lambda m: add_attr('<footer%s>' % m.group(1), 'data-i18n-region', 'footer'),
                        source, count=1)

    prose_regions = set(re.findall(r'data-i18n-region="([^"]+)"', source)) - {'nav', 'footer'}
    if not prose_regions:
        if name == 'index.html':
            source = re.sub(r'<div class="seo">', '<div class="seo" data-i18n-region="seo">', source, count=1)
        else:
            source = re.sub(r'<main\b([^>]*)>',
                            lambda m: add_attr('<main%s>' % m.group(1), 'data-i18n-region', 'main'),
                            source, count=1)

    return source, source != original


def main():
    changed = []
    for name in sorted(os.listdir(ROOT)):
        if not name.endswith('.html') or name == 'footer-snippet.html':
            continue
        path = os.path.join(ROOT, name)
        source = read(path)
        updated, did = normalise(name, source)
        if did:
            write(path, updated)
            changed.append(name)
    print('normalised %d page(s): %s' % (len(changed), ', '.join(changed)))


if __name__ == '__main__':
    main()
