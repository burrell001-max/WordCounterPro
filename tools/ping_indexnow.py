#!/usr/bin/env python3
"""Submit URLs to IndexNow.

By default every URL in sitemap.xml is submitted. You can also pass specific
URLs or paths on the command line. Requests are split into groups of at most
10,000 URLs. The key file at the repository root is public: it proves control
of the host, and GitHub Pages serves it at the web root.

    python tools/ping_indexnow.py
    python tools/ping_indexnow.py --dry-run
    python tools/ping_indexnow.py https://wordcounterpro.work/about.html
    python tools/ping_indexnow.py --dry-run about.html tools.html
"""

import argparse
import glob
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOST = 'wordcounterpro.work'
ENDPOINT = 'https://api.indexnow.org/indexnow'
MAX_URLS_PER_REQUEST = 10000


def key():
    for path in sorted(glob.glob(os.path.join(ROOT, '*.txt'))):
        name = os.path.basename(path)
        if not re.fullmatch(r'[0-9a-f]{32}\.txt', name):
            continue
        with open(path, encoding='utf-8') as handle:
            content = handle.read().strip()
        if content == name[:-4]:
            return content
    sys.exit('no <32 hex>.txt key file at the repository root with the key inside')


def sitemap_urls():
    path = os.path.join(ROOT, 'sitemap.xml')
    if not os.path.exists(path):
        sys.exit('no sitemap.xml at the repository root')
    with open(path, encoding='utf-8') as handle:
        return re.findall(r'<loc>(.*?)</loc>', handle.read(), re.S)


def normalise_url(value):
    value = value.strip()
    if value.startswith('/'):
        value = 'https://%s%s' % (HOST, value)
    elif not re.match(r'https?://', value, re.I):
        value = 'https://%s/%s' % (HOST, value.lstrip('./'))
    parts = urllib.parse.urlsplit(value)
    if parts.scheme.lower() not in ('http', 'https') or parts.netloc.lower() != HOST:
        sys.exit('URL is not on %s: %s' % (HOST, value))
    return value


def require_host(urls, source):
    wrong = []
    for url in urls:
        parts = urllib.parse.urlsplit(url)
        if parts.scheme.lower() not in ('http', 'https') or parts.netloc.lower() != HOST:
            wrong.append(url)
    if wrong:
        shown = '\n'.join('  ' + url for url in wrong[:10])
        more = '\n  ... and %d more' % (len(wrong) - 10) if len(wrong) > 10 else ''
        sys.exit('%s has %d URL(s) that are not on %s:\n%s%s\n' 
                 'Nothing was sent. Update %s to https://%s/... first.'
                 % (source, len(wrong), HOST, shown, more, source, HOST))


def unique(urls):
    out = []
    seen = set()
    for url in urls:
        if url not in seen:
            seen.add(url)
            out.append(url)
    return out


def main():
    parser = argparse.ArgumentParser(description='Submit URLs to IndexNow.')
    parser.add_argument('urls', nargs='*',
                        help='specific URLs or paths to submit instead of sitemap.xml')
    parser.add_argument('--dry-run', action='store_true',
                        help='print the payloads without sending them')
    args = parser.parse_args()

    site_key = key()
    if args.urls:
        locations = [normalise_url(value) for value in args.urls]
    else:
        locations = [value.strip() for value in sitemap_urls()]
        require_host(locations, 'sitemap.xml')
    locations = unique(locations)
    if not locations:
        sys.exit('no URLs to submit')

    key_location = 'https://%s/%s.txt' % (HOST, site_key)
    batches = [locations[i:i + MAX_URLS_PER_REQUEST]
               for i in range(0, len(locations), MAX_URLS_PER_REQUEST)]
    failed = False

    for number, batch in enumerate(batches, 1):
        payload = {
            'host': HOST,
            'key': site_key,
            'keyLocation': key_location,
            'urlList': batch,
        }
        print('Submitting %d URL(s) with key %s (batch %d of %d)' % (
            len(batch), site_key, number, len(batches)))
        if args.dry_run:
            print(json.dumps(payload, indent=2))
            continue

        request = urllib.request.Request(
            ENDPOINT,
            data=json.dumps(payload).encode('utf-8'),
            headers={'Content-Type': 'application/json; charset=utf-8'},
            method='POST')
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                print('HTTP %s %s' % (response.status, response.reason))
                if response.status not in (200, 202):
                    failed = True
        except urllib.error.HTTPError as error:
            print('HTTP %s %s' % (error.code, error.reason))
            body = error.read().decode('utf-8', 'replace').strip()
            if body:
                print(body)
            failed = True
        except Exception as error:  # noqa: BLE001 - report the exact failure
            print('IndexNow request failed: %s' % error)
            failed = True

    if args.dry_run:
        print('Dry run: nothing was sent.')
    if failed:
        sys.exit(1)


if __name__ == '__main__':
    main()
