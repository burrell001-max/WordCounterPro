#!/usr/bin/env python3
"""Report and check the meta description on every public page.

    python tools/check_descriptions.py

Prints the meta description length for every page, then lists pages with a
missing description, one under 120 characters, or one over 160 characters.
It also checks that descriptions are unique and that og:description and
twitter:description match the meta description. Exits non-zero on any problem.
"""

import html
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIN_LENGTH = 120
MAX_LENGTH = 160
# footer-snippet.html is an include, not a page. google*.html only proves site
# ownership to Search Console and is not a page.
SKIP = {'footer-snippet.html'}


def pages():
    return [name for name in sorted(os.listdir(ROOT))
            if name.endswith('.html') and name not in SKIP
            and not re.fullmatch(r'google[0-9a-f]+\.html', name)]


def read(path):
    with open(path, encoding='utf-8', newline='') as handle:
        return handle.read()


def meta_content(source, pattern):
    match = re.search(pattern, source, re.I | re.S)
    if not match:
        return None
    return html.unescape(match.group(1)).strip()


def main():
    meta_pattern = r'<meta\s+name="description"\s+content="(.*?)"\s*/?>'
    og_pattern = r'<meta\s+property="og:description"\s+content="(.*?)"\s*/?>'
    twitter_pattern = r'<meta\s+name="twitter:description"\s+content="(.*?)"\s*/?>'

    rows = []
    missing = []
    short = []
    long = []
    duplicates = []
    mismatched = []
    seen = {}

    for name in pages():
        source = read(os.path.join(ROOT, name))
        description = meta_content(source, meta_pattern)
        if not description:
            missing.append(name)
            rows.append((name, None, 'MISSING'))
            continue

        length = len(description)
        status = 'ok'
        if length < MIN_LENGTH:
            short.append((name, length))
            status = 'SHORT'
        elif length > MAX_LENGTH:
            long.append((name, length))
            status = 'LONG'
        rows.append((name, length, status))

        if description in seen:
            duplicates.append((name, seen[description]))
        else:
            seen[description] = name

        if meta_content(source, og_pattern) != description:
            mismatched.append((name, 'og:description'))
        if meta_content(source, twitter_pattern) != description:
            mismatched.append((name, 'twitter:description'))

    print('%-56s %6s  %s' % ('page', 'chars', 'status'))
    print('-' * 72)
    for name, length, status in rows:
        shown = '-' if length is None else str(length)
        print('%-56s %6s  %s' % (name, shown, status))

    print('\nMissing description (%d):' % len(missing))
    for name in missing:
        print('  %s' % name)

    print('\nUnder %d characters (%d):' % (MIN_LENGTH, len(short)))
    for name, length in short:
        print('  %s: %d' % (name, length))

    print('\nOver %d characters (%d):' % (MAX_LENGTH, len(long)))
    for name, length in long:
        print('  %s: %d' % (name, length))

    print('\nDuplicate descriptions (%d):' % len(duplicates))
    for name, first in duplicates:
        print('  %s duplicates %s' % (name, first))

    print('\nInconsistent og/twitter descriptions (%d):' % len(mismatched))
    for name, tag in mismatched:
        print('  %s: %s differs from meta description' % (name, tag))

    print('\nChecked %d pages: %d missing, %d under %d, %d over %d, '
          '%d duplicate, %d inconsistent.' % (
              len(rows), len(missing), len(short), MIN_LENGTH,
              len(long), MAX_LENGTH, len(duplicates), len(mismatched)))

    if missing or short or long or duplicates or mismatched:
        sys.exit(1)


if __name__ == '__main__':
    main()
