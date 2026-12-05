"""Rebuild only the shared chrome label packs (i18n/chrome.<lang>.json).

Useful when nav/UI wording changes: the labels are small and shared by every
page, so they can be refreshed without re-translating all page packs.

    python tools/i18n_labels.py it nl
"""
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import i18n_build as B  # noqa: E402


def app_strings():
    """Same extraction the full build uses for strings app.js writes at runtime."""
    found = {}
    path = os.path.join(B.ROOT, 'assets', 'app.js')
    if not os.path.exists(path):
        return found
    text = B.read(path)
    for match in re.finditer(r"'((?:[A-Z][^'\\]{5,90}))'", text):
        value = match.group(1).strip()
        if B.looks_translatable(value):
            found['app.' + hashlib.sha1(value.encode()).hexdigest()[:8]] = value
    return found


def main(langs):
    labels, conflicts = B.collect_labels()
    extra = app_strings()
    print('labels: %d, app strings: %d' % (len(labels), len(extra)), flush=True)

    for lang in langs:
        print('== %s ==' % lang, flush=True)
        label_table = B.translate_many(list(labels.values()), lang)
        chrome = {}
        for key, english in labels.items():
            chrome[key] = B.glossary_for(key, lang) or label_table.get(english, english)
        if extra:
            app_table = B.translate_many(list(extra.values()), lang)
            for key, english in extra.items():
                chrome[key] = app_table.get(english, english)
        # Reverse map: English source text -> translation, used by app.js labels.
        for key, english in labels.items():
            if len(english) <= 90:
                chrome['en.' + english] = chrome.get(key, english)
        chrome['ui.language'] = B.glossary_for('ui.language', lang) or chrome.get('ui.language', 'Language')
        B.write(os.path.join(B.CHROME_DIR, 'chrome.%s.json' % lang),
                json.dumps(chrome, ensure_ascii=False, indent=0))
        print('  wrote chrome.%s.json (%d keys)' % (lang, len(chrome)), flush=True)


if __name__ == '__main__':
    main(sys.argv[1:] or ['es'])
