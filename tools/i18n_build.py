#!/usr/bin/env python3
"""Build the WordCounterPro language packs from the English pages.

English markup stays the source of truth. This script reads every page,
takes the regions marked with data-i18n-region, the labels marked with
data-i18n, the head metadata and the JSON-LD strings, translates them once
per language, and writes:

    i18n/pages/<page>.<lang>.json   translated regions, metadata and JSON-LD
    i18n/chrome.<lang>.json         shared UI labels ([data-i18n] keys)
    i18n-languages.js               languages with a complete pack set

Only text is sent for translation: tags are replaced with [[n]] tokens and
restored afterwards, so the markup comes back byte for byte. If a token does
not survive the round trip, that unit falls back to per-text-node translation.

Run from the repository root:

    python tools/i18n_build.py            # every language, every page
    python tools/i18n_build.py --lang fr  # one language
    python tools/i18n_build.py --page blog.html --dry-run
"""

import argparse
import hashlib
import html as htmllib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_PATH = os.path.join(ROOT, 'tools', '.i18n-cache.json')
PAGES_DIR = os.path.join(ROOT, 'i18n', 'pages')
CHROME_DIR = os.path.join(ROOT, 'i18n')
ENDPOINT = 'https://clients5.google.com/translate_a/t?client=dict-chrome-ex&sl=en&tl='
HEADERS = {
    'User-Agent': ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                   '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'),
    'Accept': 'application/json',
    'Accept-Language': 'en-US,en;q=0.9',
}
LANGS = ['es', 'fr', 'de', 'pt', 'it', 'nl', 'ja', 'ko', 'ar']

# Navigation, footer and interface labels are short enough that a translator
# without context guesses wrong ("Home" becomes "Maison"). These are reviewed
# by hand; everything else is machine translated and cached.
GLOSSARY = {
    'nav.menu': ['Menú', 'Menu', 'Menü', 'Menu', 'Menu', 'Menu', 'メニュー', '메뉴', 'القائمة'],
    'nav.home': ['Inicio', 'Accueil', 'Startseite', 'Início', 'Home', 'Home', 'ホーム', '홈', 'الرئيسية'],
    'nav.tools': ['Herramientas', 'Outils', 'Tools', 'Ferramentas', 'Strumenti', 'Tools',
                  'ツール', '도구', 'الأدوات'],
    'nav.tools.all': ['Más herramientas', "Plus d'outils", 'Weitere Tools', 'Mais ferramentas',
                      'Altri strumenti', 'Meer tools', 'その他のツール', '도구 더 보기',
                      'المزيد من الأدوات'],
    'home.h1': ['Contador de palabras y caracteres', 'Compteur de mots et de caractères',
                'Wort- und Zeichenzähler', 'Contador de palavras e caracteres',
                'Contatore di parole e caratteri', 'Woorden- en tekenteller',
                '単語・文字数カウンター', '단어 및 문자 수 세기', 'عدّاد الكلمات والأحرف'],
    'tool.counter': ['Contador de palabras y caracteres', 'Compteur de mots et de caractères',
                     'Wort- und Zeichenzähler', 'Contador de palavras e caracteres',
                     'Contatore di parole e caratteri', 'Woorden- en tekenteller',
                     '単語・文字数カウンター', '단어 및 문자 수 세기', 'عدّاد الكلمات والأحرف'],
    'tool.counter.hint': ['Recuento en vivo, tiempo de lectura, Flow Score',
                          'Comptage en direct, temps de lecture, Flow Score',
                          'Live-Zählung, Lesezeit, Flow Score',
                          'Contagem ao vivo, tempo de leitura, Flow Score',
                          'Conteggio live, tempo di lettura, Flow Score',
                          'Live tellen, leestijd, Flow Score',
                          'リアルタイム集計、読了時間、Flow Score',
                          '실시간 집계, 읽기 시간, Flow Score',
                          'عدّ فوري ووقت القراءة وFlow Score'],
    'tool.keyword': ['Densidad de palabras clave', 'Densité de mots-clés', 'Keyword-Dichte',
                     'Densidade de palavras-chave', 'Densità delle parole chiave',
                     'Zoekwoorddichtheid', 'キーワード密度', '키워드 밀도',
                     'كثافة الكلمات المفتاحية'],
    'tool.keyword.hint': ['Palabras y frases repetidas', 'Mots et expressions répétés',
                          'Wiederholte Wörter und Phrasen', 'Palavras e frases repetidas',
                          'Parole e frasi ripetute', 'Herhaalde woorden en zinnen',
                          '繰り返される語句', '반복되는 단어와 구문', 'الكلمات والعبارات المتكررة'],
    'tool.readability': ['Puntuación de legibilidad', 'Score de lisibilité', 'Lesbarkeitswert',
                         'Pontuação de legibilidade', 'Punteggio di leggibilità',
                         'Leesbaarheidsscore', '読みやすさスコア', '가독성 점수',
                         'درجة سهولة القراءة'],
    'tool.readability.hint': ['Flesch, Fog, SMOG y ARI', 'Flesch, Fog, SMOG et ARI',
                              'Flesch, Fog, SMOG und ARI', 'Flesch, Fog, SMOG e ARI',
                              'Flesch, Fog, SMOG e ARI', 'Flesch, Fog, SMOG en ARI',
                              'Flesch、Fog、SMOG、ARI', 'Flesch, Fog, SMOG, ARI',
                              'Flesch وFog وSMOG وARI'],
    'tool.syllable': ['Contador de caracteres y sílabas', 'Compteur de caractères et de syllabes',
                      'Zeichen- und Silbenzähler', 'Contador de caracteres e sílabas',
                      'Contatore di caratteri e sillabe', 'Tekens- en lettergrepen teller',
                      '文字数・音節カウンター', '문자 및 음절 수 세기', 'عدّاد الأحرف والمقاطع'],
    'tool.case': ['Mayúsculas y limpieza', 'Casse et nettoyage',
                  'Groß-/Kleinschreibung und Bereinigung', 'Maiúsculas e limpeza',
                  'Maiuscole e pulizia', 'Hoofdletters en opschonen',
                  '大文字小文字と整形', '대소문자 및 텍스트 정리', 'حالة الأحرف وتنظيف النص'],
    'tool.case.hint': ['Corrige mayúsculas y formato', 'Corrige les majuscules et la mise en forme',
                       'Großschreibung und Formatierung korrigieren',
                       'Corrige maiúsculas e formatação', 'Corregge maiuscole e formattazione',
                       'Herstel hoofdletters en opmaak', '大文字と書式を修正',
                       '대소문자와 서식 수정', 'صحّح الأحرف الكبيرة والتنسيق'],
    'tool.cleaner': ['Limpiador de texto', 'Nettoyeur de texte', 'Textbereinigung',
                     'Limpador de texto', 'Pulitore di testo', 'Tekst opschonen',
                     'テキスト整形', '텍스트 정리', 'منظّف النصوص'],
    'tool.all': ['Todas las herramientas', 'Tous les outils', 'Alle Tools',
                 'Todas as ferramentas', 'Tutti gli strumenti', 'Alle tools',
                 'すべてのツール', '모든 도구', 'كل الأدوات'],
    'quicktools.label': ['Herramientas principales', 'Outils principaux', 'Haupttools',
                         'Ferramentas principais', 'Strumenti principali',
                         'Belangrijkste tools', '主なツール', '주요 도구', 'الأدوات الرئيسية'],
    'nav.blog': ['Blog', 'Blog', 'Blog', 'Blog', 'Blog', 'Blog', 'ブログ', '블로그', 'المدونة'],
    'nav.more': ['Más', 'Plus', 'Mehr', 'Mais', 'Altro', 'Meer', 'その他', '더 보기', 'المزيد'],
    'nav.how': ['Cómo funciona', 'Comment ça marche', 'So funktioniert es', 'Como funciona',
                'Come funziona', 'Hoe het werkt', '使い方', '작동 방식', 'كيف يعمل'],
    'nav.about': ['Sobre nosotros', 'À propos', 'Über uns', 'Sobre nós', 'Chi siamo', 'Over ons',
                  '私たちについて', '소개', 'من نحن'],
    'nav.contact': ['Contacto', 'Contact', 'Kontakt', 'Contato', 'Contatti', 'Contact',
                    'お問い合わせ', '문의', 'اتصل بنا'],
    'nav.bug': ['Informar de un error', 'Signaler un bug', 'Fehler melden', 'Relatar um erro',
                'Segnala un bug', 'Een fout melden', '不具合を報告', '버그 신고', 'الإبلاغ عن خطأ'],
    'nav.privacy': ['Política de privacidad', 'Politique de confidentialité', 'Datenschutz',
                    'Política de privacidade', 'Informativa sulla privacy', 'Privacybeleid',
                    'プライバシーポリシー', '개인정보 처리방침', 'سياسة الخصوصية'],
    'nav.terms': ['Condiciones de uso', "Conditions d'utilisation", 'Nutzungsbedingungen',
                  'Termos de uso', 'Termini di utilizzo', 'Gebruiksvoorwaarden', '利用規約',
                  '이용약관', 'شروط الاستخدام'],
    'nav.sitemap': ['Mapa del sitio', 'Plan du site', 'Sitemap', 'Mapa do site', 'Mappa del sito',
                    'Sitemap', 'サイトマップ', '사이트맵', 'خريطة الموقع'],
    'brand.tagline': ['Cada palabra cuenta', 'Chaque mot compte', 'Jedes Wort zählt',
                      'Cada palavra conta', 'Ogni parola conta', 'Elk woord telt',
                      '一語一語が大切', '모든 단어가 중요합니다', 'كل كلمة لها قيمتها'],
    'ui.skip': ['Ir al contenido', 'Aller au contenu', 'Zum Inhalt springen', 'Ir para o conteúdo',
                'Vai al contenuto', 'Naar de inhoud', '本文へスキップ', '본문으로 건너뛰기',
                'انتقل إلى المحتوى'],
    'ui.language': ['Idioma', 'Langue', 'Sprache', 'Idioma', 'Lingua', 'Taal', '言語', '언어', 'اللغة'],
    'ui.advertisement': ['Publicidad', 'Publicité', 'Anzeige', 'Anúncio', 'Pubblicità', 'Advertentie',
                         '広告', '광고', 'إعلان'],
    'ui.clear': ['Borrar', 'Effacer', 'Leeren', 'Limpar', 'Cancella', 'Wissen', 'クリア', '지우기', 'مسح'],
    'ui.copy': ['Copiar', 'Copier', 'Kopieren', 'Copiar', 'Copia', 'Kopiëren', 'コピー', '복사', 'نسخ'],
    'ui.copied': ['Copiado', 'Copié', 'Kopiert', 'Copiado', 'Copiato', 'Gekopieerd', 'コピーしました',
                  '복사됨', 'تم النسخ'],
    'footer.tagline': [
        'Un contador de palabras gratuito y privado que funciona en tu navegador.',
        'Un compteur de mots gratuit et privé qui fonctionne dans votre navigateur.',
        'Ein kostenloser, privater Wortzähler, der in Ihrem Browser läuft.',
        'Um contador de palavras gratuito e privado que funciona no seu navegador.',
        'Un contatore di parole gratuito e privato che funziona nel browser.',
        'Een gratis, privé woordenteller die in je browser werkt.',
        'ブラウザで動く、無料でプライベートな文字数カウンターです。',
        '브라우저에서 실행되는 무료 개인 정보 보호 단어 카운터입니다.',
        'عدّاد كلمات مجاني وخاص يعمل في متصفحك.'],
    'footer.links': ['Enlaces', 'Liens', 'Links', 'Links', 'Link', 'Links', 'リンク', '링크', 'روابط'],
    'footer.about': ['sobre nosotros', 'à propos', 'über uns', 'sobre nós', 'chi siamo', 'over ons',
                     '私たちについて', '소개', 'من نحن'],
    'footer.sitemap': ['mapa del sitio', 'plan du site', 'sitemap', 'mapa do site', 'mappa del sito',
                       'sitemap', 'サイトマップ', '사이트맵', 'خريطة الموقع'],
    'footer.terms': ['condiciones de uso', "conditions d'utilisation", 'nutzungsbedingungen',
                     'termos de uso', 'termini di utilizzo', 'gebruiksvoorwaarden', '利用規約',
                     '이용약관', 'شروط الاستخدام'],
    'footer.privacy': ['política de privacidad', 'politique de confidentialité', 'datenschutz',
                       'política de privacidade', 'informativa sulla privacy', 'privacybeleid',
                       'プライバシーポリシー', '개인정보 처리방침', 'سياسة الخصوصية'],
    'footer.contact': ['contacto', 'contact', 'kontakt', 'contato', 'contatti', 'contact',
                       'お問い合わせ', '문의', 'اتصل بنا'],
    'footer.bug': ['informar de un error', 'signaler un bug', 'fehler melden', 'relatar um erro',
                   'segnala un bug', 'een fout melden', '不具合を報告', '버그 신고', 'الإبلاغ عن خطأ'],
    'footer.tools': ['más herramientas', "plus d'outils", 'weitere tools', 'mais ferramentas',
                     'altri strumenti', 'meer tools', 'その他のツール', '도구 더 보기', 'المزيد من الأدوات'],
}
LANG_INDEX = {code: index for index, code in enumerate(LANGS)}


def glossary_for(key, lang):
    values = GLOSSARY.get(key)
    if not values:
        return None
    return values[LANG_INDEX[lang]]
SKIP_PAGES = {'footer-snippet.html', 'sitemap.xml'}

BLOCK_TAGS = ('p', 'li', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'td', 'th', 'summary',
              'dd', 'dt', 'blockquote', 'figcaption', 'caption', 'div', 'section',
              'article', 'aside', 'header', 'footer', 'nav', 'main', 'ul', 'ol',
              'table', 'thead', 'tbody', 'tr', 'details', 'form', 'label', 'body')
BLOCK_RE = re.compile(r'<(%s)\b[^>]*>' % '|'.join(BLOCK_TAGS), re.I)
TAG_RE = re.compile(r'<[^>]+>')
TOKEN = '[[%d]]'


# ----------------------------------------------------------------------------
# cache
# ----------------------------------------------------------------------------
def load_cache():
    try:
        with open(CACHE_PATH, encoding='utf-8') as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


CACHE = load_cache()


def save_cache():
    """Write through a temporary file so an interrupted run cannot truncate it."""
    os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
    temp_path = CACHE_PATH + '.tmp'
    with open(temp_path, 'w', encoding='utf-8') as handle:
        json.dump(CACHE, handle, ensure_ascii=False)
    os.replace(temp_path, CACHE_PATH)


def cache_key(text, lang):
    return hashlib.sha1((lang + '\x00' + text).encode('utf-8')).hexdigest()


# ----------------------------------------------------------------------------
# translation
# ----------------------------------------------------------------------------
def request_batch(texts, lang):
    """Translate up to a URL-sized batch. Returns one string per input."""
    params = '&'.join('q=' + urllib.parse.quote(text) for text in texts)
    url = ENDPOINT + lang + '&' + params
    delay = 2.0
    last = None
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=45) as response:
                raw = response.read().decode('utf-8')
            data = json.loads(raw)
            if isinstance(data, str):
                data = [data]
            if isinstance(data, dict):
                data = [data.get('sentences') or data.get('trans') or '']
            out = []
            for item in data:
                if isinstance(item, list):
                    out.append(''.join(str(part) for part in item))
                elif isinstance(item, dict):
                    out.append(str(item.get('trans') or ''))
                else:
                    out.append(str(item))
            if len(out) != len(texts):
                raise ValueError('expected %d results, got %d' % (len(texts), len(out)))
            return out
        except Exception as error:  # noqa: BLE001 - retry network and parse errors
            last = error
            time.sleep(delay)
            delay = min(delay * 2, 30)
    raise RuntimeError('translation failed for %s: %s' % (lang, last))


def translate_many(texts, lang, dry_run=False):
    """Translate a list of plain strings, using the cache and batching."""
    unique = []
    seen = set()
    for text in texts:
        if text and text not in seen:
            seen.add(text)
            unique.append(text)

    missing = []
    for text in unique:
        key = cache_key(text, lang)
        if key not in CACHE and text not in missing:
            missing.append(text)

    if dry_run:
        return {text: text for text in unique}

    position = 0
    batch_no = 0
    while position < len(missing):
        batch = []
        size = 0
        while position < len(missing):
            candidate = missing[position]
            cost = len(urllib.parse.quote(candidate)) + 6
            if batch and size + cost > 5200:
                break
            batch.append(candidate)
            size += cost
            position += 1
        translated = request_batch(batch, lang)
        for source, target in zip(batch, translated):
            CACHE[cache_key(source, lang)] = target
        batch_no += 1
        if batch_no % 10 == 0:
            save_cache()
            print('  %s: %d/%d strings' % (lang, position, len(missing)), flush=True)
        time.sleep(0.35)
    save_cache()

    return {text: CACHE.get(cache_key(text, lang), text) for text in unique}


# ----------------------------------------------------------------------------
# extraction
# ----------------------------------------------------------------------------
def read(path):
    with open(path, encoding='utf-8', newline='') as handle:
        return handle.read()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='') as handle:
        handle.write(text)


def find_element_inner(source, name):
    """Return the innerHTML of the element carrying data-i18n-region="name"."""
    pattern = re.compile(r'<([a-zA-Z][\w-]*)\b[^>]*data-i18n-region="%s"[^>]*>' % re.escape(name), re.I)
    match = pattern.search(source)
    if not match:
        return None
    tag = match.group(1).lower()
    start = match.end()
    depth = 1
    scanner = re.compile(r'</?%s\b[^>]*>' % tag, re.I)
    for tag_match in scanner.finditer(source, start):
        if tag_match.group().startswith('</'):
            depth -= 1
            if depth == 0:
                return source[start:tag_match.start()]
        elif not tag_match.group().endswith('/>'):
            depth += 1
    return None


def regions_of(source):
    names = re.findall(r'data-i18n-region="([^"]+)"', source)
    out = []
    # The header is shared by every page and translated from the chrome label
    # packs, so it is never copied into per-page packs.
    for name in dict.fromkeys(n for n in names if n != 'nav'):
        inner = find_element_inner(source, name)
        if inner is not None:
            out.append((name, inner))
    return out


def meta_of(source):
    def one(pattern):
        match = re.search(pattern, source, re.I | re.S)
        return htmllib.unescape(match.group(1)).strip() if match else ''

    return {
        'title': one(r'<title>(.*?)</title>'),
        'description': one(r'<meta name="description" content="(.*?)"'),
        'ogTitle': one(r'<meta property="og:title" content="(.*?)"'),
        'ogDescription': one(r'<meta property="og:description" content="(.*?)"'),
        'twitterTitle': one(r'<meta name="twitter:title" content="(.*?)"'),
        'twitterDescription': one(r'<meta name="twitter:description" content="(.*?)"'),
    }


def label_pairs(source):
    """[(key, english text)] for data-i18n and the attribute hooks."""
    pairs = []
    for key in re.findall(r'data-i18n="([^"]+)"', source):
        pairs.append(key)
    return pairs


def ld_blocks(source):
    return re.findall(r'<script type="application/ld\+json">(.*?)</script>', source, re.S)


def ld_strings(source):
    out = []
    for block in ld_blocks(source):
        try:
            data = json.loads(block)
        except ValueError:
            continue
        stack = [data]
        while stack:
            node = stack.pop()
            if isinstance(node, dict):
                stack.extend(node.values())
            elif isinstance(node, list):
                stack.extend(node)
            elif isinstance(node, str):
                if looks_translatable(node) and node not in out:
                    out.append(node)
    return out


def looks_translatable(text):
    if len(text) < 4 or ' ' not in text:
        return False
    if text.startswith('http') or text.startswith('#'):
        return False
    if re.fullmatch(r'[\d\-\s]+', text):
        return False
    return True


# ----------------------------------------------------------------------------
# HTML unit splitting
# ----------------------------------------------------------------------------
def split_units(fragment):
    """Split a region into leaf block interiors plus loose inline runs.

    Returns (parts, units) where parts alternates raw markup and unit indexes.
    """
    parts = []
    units = []
    index = 0
    pending_start = 0

    def flush_inline(end):
        if end > pending_start:
            chunk = fragment[pending_start:end]
            if TAG_RE.sub('', chunk).strip():
                units.append(chunk)
                parts.append(('unit', len(units) - 1))
            else:
                parts.append(('raw', chunk))

    while index < len(fragment):
        match = BLOCK_RE.search(fragment, index)
        if not match:
            break
        tag = match.group(1).lower()
        if match.start() > pending_start:
            flush_inline(match.start())
        close = fragment.lower().find('</%s>' % tag, match.end())
        # account for nesting of the same tag
        depth = 1
        scan = match.end()
        while depth:
            nxt_open = re.compile(r'<%s\b[^>]*>' % tag, re.I).search(fragment, scan)
            nxt_close = re.compile(r'</%s\s*>' % tag, re.I).search(fragment, scan)
            if not nxt_close:
                close = -1
                break
            if nxt_open and nxt_open.start() < nxt_close.start():
                depth += 1
                scan = nxt_open.end()
            else:
                depth -= 1
                scan = nxt_close.end()
                if depth == 0:
                    close = nxt_close.start()
        if close < 0:
            break
        inner = fragment[match.end():close]
        end = fragment.lower().find('>', close) + 1

        if BLOCK_RE.search(inner):
            parts.append(('raw', fragment[match.start():match.end()]))
            sub_parts, sub_units = split_units(inner)
            base = len(units)
            units.extend(sub_units)
            for kind, value in sub_parts:
                parts.append((kind, base + value) if kind == 'unit' else (kind, value))
            parts.append(('raw', fragment[close:end]))
        else:
            if TAG_RE.sub('', inner).strip():
                units.append(inner)
                parts.append(('raw', fragment[match.start():match.end()]))
                parts.append(('unit', len(units) - 1))
                parts.append(('raw', fragment[close:end]))
            else:
                parts.append(('raw', fragment[match.start():end]))

        index = end
        pending_start = end

    flush_inline(len(fragment))
    return parts, units


def tokenize(fragment):
    tags = []

    def replacement(match):
        tags.append(match.group())
        return TOKEN % (len(tags) - 1)

    return TAG_RE.sub(replacement, fragment), tags


def untokenize(text, tags):
    used = [int(n) for n in re.findall(r'\[\[(\d+)\]\]', text)]
    if sorted(used) != list(range(len(tags))):
        return None
    return re.sub(r'\[\[(\d+)\]\]', lambda m: tags[int(m.group(1))], text)


CASE_LANGS = {'es', 'fr', 'de', 'pt', 'it', 'nl'}


def recase(source, translated, lang):
    """Restore a leading capital the translator dropped ("guías" for "Guides")."""
    if lang not in CASE_LANGS:
        return translated
    source_text = TAG_RE.sub('', source).strip()
    if not source_text or not source_text[0].isupper():
        return translated
    index = 0
    while index < len(translated):
        char = translated[index]
        if char == '<':
            end = translated.find('>', index)
            if end == -1:
                break
            index = end + 1
            continue
        if translated.startswith('[[', index):
            end = translated.find(']]', index)
            if end == -1:
                break
            index = end + 2
            continue
        if char.isalpha():
            return translated[:index] + char.upper() + translated[index + 1:] if char.islower() else translated
        index += 1
    return translated


def fallback_translate(fragment, table):
    pieces = re.split(r'(<[^>]+>)', fragment)
    out = []
    for piece in pieces:
        if piece.startswith('<'):
            out.append(piece)
        elif piece.strip():
            out.append(table.get(piece, piece))
    return ''.join(out)


def translate_html(fragment, lang, dry_run=False):
    """Translate a region, keeping every tag and attribute intact."""
    parts, units = split_units(fragment)
    if not units:
        return fragment

    tokenised = []
    tag_sets = []
    for unit in units:
        text, tags = tokenize(unit)
        tokenised.append(text)
        tag_sets.append(tags)

    plain = [text for text in tokenised if TAG_RE.sub('', text).strip()]
    table = translate_many(plain, lang, dry_run=dry_run)
    # plain text fallback map for units whose tokens did not survive
    fallback_map = translate_many(
        [piece for unit in units for piece in re.split(r'(<[^>]+>)', unit) if not piece.startswith('<') and piece.strip()],
        lang, dry_run=dry_run)

    rebuilt = []
    for kind, value in parts:
        if kind == 'raw':
            rebuilt.append(value)
            continue
        text = tokenised[value]
        translated = table.get(text, text)
        restored = untokenize(translated, tag_sets[value])
        if restored is None:
            restored = fallback_translate(units[value], fallback_map)
        rebuilt.append(recase(units[value], restored, lang))
    return ''.join(rebuilt)


# ----------------------------------------------------------------------------
# build
# ----------------------------------------------------------------------------
def page_files():
    names = sorted(name for name in os.listdir(ROOT) if name.endswith('.html'))
    return [name for name in names if name not in SKIP_PAGES]


def collect_labels():
    """key -> English label, taken from the English pages."""
    labels = {}
    conflicts = []
    for name in page_files():
        source = read(os.path.join(ROOT, name))
        for key in re.findall(r'data-i18n="([^"]+)"', source):
            if key in labels:
                continue
            # first non-empty text of an element with that key
            pattern = re.compile(r'<([a-zA-Z][\w-]*)\b[^>]*data-i18n="%s"[^>]*>(.*?)</\1>' % re.escape(key), re.S)
            match = pattern.search(source)
            text = ''
            if match:
                text = re.sub(r'<[^>]+>', '', match.group(2))
                text = htmllib.unescape(text).strip()
            if text:
                labels[key] = text
        # attribute hooks: the key names the English attribute text, whatever
        # order the attributes happen to be written in
        for tag in re.findall(r'<[a-zA-Z][^>]*>', source):
            for hook, attr in (('data-i18n-placeholder', 'placeholder'), ('data-i18n-aria-label', 'aria-label'),
                               ('data-i18n-title', 'title'), ('data-i18n-alt', 'alt'),
                               ('data-i18n-tip', 'data-tip')):
                hook_match = re.search(r'%s="([^"]+)"' % hook, tag)
                if not hook_match:
                    continue
                key = hook_match.group(1)
                if key in labels:
                    continue
                value = re.search(r'\b%s="([^"]*)"' % attr, tag)
                if value and value.group(1).strip():
                    labels[key] = value.group(1).strip()
    # Editor page UI text (toolbar, dialogs, aside headings) has no data-i18n
    # attribute in the original markup, so harvest its text nodes as extra
    # dictionary entries. The language layer replaces matching text nodes.
    index_path = os.path.join(ROOT, 'index.html')
    if os.path.exists(index_path):
        body = read(index_path).split('<body', 1)[-1]
        body = re.sub(r'<script\b.*?</script>', ' ', body, flags=re.S | re.I)
        body = re.sub(r'<style\b.*?</style>', ' ', body, flags=re.S | re.I)
        body = re.sub(r'<textarea\b.*?</textarea>', ' ', body, flags=re.S | re.I)
        known = set(labels.values())
        for raw in re.findall(r'>([^<>]+)<', body):
            text = htmllib.unescape(raw).strip()
            if not looks_translatable(text) or len(text) > 90:
                continue
            if text in known:
                continue
            known.add(text)
            labels['auto.' + hashlib.sha1(text.encode('utf-8')).hexdigest()[:8]] = text
    return labels, conflicts


def build(langs, only_page=None, dry_run=False):
    labels, _ = collect_labels()
    print('labels: %d' % len(labels), flush=True)

    app_strings = {}
    app_source = os.path.join(ROOT, 'assets', 'app.js')
    if os.path.exists(app_source):
        app_text = read(app_source)
        for match in re.finditer(r"'((?:[A-Z][^'\\]{5,90}))'", app_text):
            value = match.group(1).strip()
            if looks_translatable(value):
                app_strings['app.' + hashlib.sha1(value.encode()).hexdigest()[:8]] = value
    print('app strings: %d' % len(app_strings), flush=True)

    pages = [only_page] if only_page else page_files()

    for lang in langs:
        print('== %s ==' % lang, flush=True)
        label_table = translate_many(list(labels.values()), lang, dry_run=dry_run)
        chrome = {}
        for key, english in labels.items():
            chrome[key] = glossary_for(key, lang) or label_table.get(english, english)
        if app_strings:
            app_table = translate_many(list(app_strings.values()), lang, dry_run=dry_run)
            for key, english in app_strings.items():
                chrome[key] = app_table.get(english, english)
        # The reverse map powers in-place translation of labels that app.js
        # writes after load; it is keyed by the English source text.
        for key, english in labels.items():
            if len(english) <= 90:
                chrome['en.' + english] = chrome.get(key, english)
        chrome['ui.language'] = glossary_for('ui.language', lang) or chrome.get('ui.language', 'Language')
        write(os.path.join(CHROME_DIR, 'chrome.%s.json' % lang),
              json.dumps(chrome, ensure_ascii=False, indent=0))

        for name in pages:
            source = read(os.path.join(ROOT, name))
            regions = regions_of(source)
            if not regions:
                print('  skip (no regions): %s' % name, flush=True)
                continue
            meta = meta_of(source)
            meta_table = translate_many([value for value in meta.values() if value], lang, dry_run=dry_run)
            translated_meta = {key: meta_table.get(value, value) for key, value in meta.items() if value}

            sections = []
            for region_name, inner in regions:
                sections.append({
                    'sel': region_name,
                    'html': translate_html(inner, lang, dry_run=dry_run),
                })

            ld = {}
            strings = ld_strings(source)
            if strings:
                ld_table = translate_many(strings, lang, dry_run=dry_run)
                ld = {english: ld_table.get(english, english) for english in strings}
                ld = {key: value for key, value in ld.items() if value != key}

            pack = {'v': 1, 'meta': translated_meta, 'sections': sections, 'ld': ld}
            write(os.path.join(PAGES_DIR, '%s.%s.json' % (name[:-5], lang)),
                  json.dumps(pack, ensure_ascii=False))
            print('  %s' % name, flush=True)

    write_languages(pages)


def write_languages(pages=None):
    pages = pages or page_files()
    ready = ['en']
    for lang in LANGS:
        complete = True
        for name in pages:
            slug = name[:-5]
            path = os.path.join(PAGES_DIR, '%s.%s.json' % (slug, lang))
            if not os.path.exists(path):
                complete = False
                break
        if complete:
            ready.append(lang)
    write(os.path.join(ROOT, 'assets', 'i18n-languages.js'),
          '/* Languages with a complete page-pack set (generated by tools/i18n_build.py). */\r\n'
          'window.I18N_AVAILABLE = %s;\r\n' % json.dumps(ready))
    print('available languages: %s' % ', '.join(ready), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--lang', action='append', help='only this language (repeatable)')
    parser.add_argument('--page', help='only this page file name')
    parser.add_argument('--dry-run', action='store_true', help='no network, English copy')
    parser.add_argument('--languages-only', action='store_true', help='rewrite i18n-languages.js')
    args = parser.parse_args()

    if args.languages_only:
        write_languages()
        return

    langs = args.lang or LANGS
    build(langs, only_page=args.page, dry_run=args.dry_run)


if __name__ == '__main__':
    main()
