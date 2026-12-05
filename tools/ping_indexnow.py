#!/usr/bin/env python3
"""Submit every URL in sitemap.xml to IndexNow.

The key file at the repository root is public: it proves control of the host.
Bing, Yahoo and other participating engines read it from there.

    python tools/ping_indexnow.py            # submit all sitemap URLs
    python tools/ping_indexnow.py --dry-run  # print what would be sent
"""

import argparse
import glob
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOST = 'burrell001-max.github.io'
ENDPOINT = 'https://api.indexnow.org/indexnow'


def key():
    for path in glob.glob(os.path.join(ROOT, '*.txt')):
        name = os.path.basename(path)
        if re.fullmatch(r'[0-9a-f]{32}\.txt', name):
            return name[:-4]
    return None


def urls():
    with open(os.path.join(ROOT, 'sitemap.xml'), encoding='utf-8') as handle:
        return re.findall(r'<loc>(.*?)</loc>', handle.read())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()

    site_key = key()
    if not site_key:
        sys.exit('no <32 hex>.txt key file at the repository root')
    locations = urls()
    payload = {
        'host': HOST,
        'key': site_key,
        'keyLocation': 'https://%s/WordCounterPro/%s.txt' % (HOST, site_key),
        'urlList': locations,
    }
    print('submitting %d URL(s) with key %s' % (len(locations), site_key))
    if args.dry_run:
        print(json.dumps(payload, indent=2)[:1200])
        return
    request = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json; charset=utf-8'},
        method='POST')
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            print('HTTP %s %s' % (response.status, response.reason))
    except Exception as error:  # noqa: BLE001 - report the exact failure
        sys.exit('IndexNow request failed: %s' % error)


if __name__ == '__main__':
    main()
