#!/usr/bin/env python3
"""Generate blog.html and tools.html from the pages on disk.

Titles, descriptions, dates, authors and reading times are read from each
article's own metadata, so the index cannot drift from the articles.

    python tools/build_indexes.py
    python tools/build_indexes.py --check
"""

import argparse
import html
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_sitemap  # noqa: E402 - same folder, adds the hreflang block

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Canonical site origin. Keep in step with tools/build_sitemap.py.
BASE = 'https://burrell001-max.github.io/WordCounterPro/'

TOOLS = [
    ('index.html', 'Word Counter & Character Counter',
     'Words, characters, sentences, paragraphs, reading time and level, Flow Score and keyword density as you type.'),
    ('keyword-density-analyzer.html', 'Keyword Density Analyzer',
     'See how often each word and phrase appears, as a percentage and per 1,000 words.'),
    ('readability-score-calculator.html', 'Readability Score Calculator',
     'Flesch Reading Ease, Flesch–Kincaid, Gunning Fog, SMOG, ARI and Coleman–Liau, with a plain-language verdict.'),
    ('syllable-counter.html', 'Character & Syllable Counter',
     'Characters with and without spaces, letters, digits, syllables and syllables per word.'),
    ('manuscript-length-converter.html', 'Manuscript Length Converter',
     'Turn a word count into pages, reading time, speaking time and handwriting time.'),
    ('case-converter.html', 'Case Converter',
     'UPPERCASE, lowercase, Title Case and Sentence case in one click.'),
    ('text-cleaner.html', 'Text Cleaner',
     'Remove extra spaces, blank lines, line breaks, HTML tags, duplicate lines and emoji.'),
    ('goal-tracker.html', 'Goal Tracker',
     'Set a word or character target and watch a progress bar as you write.'),
    ('voice-proofreader.html', 'Voice Proofreader',
     'Hear your draft read aloud to catch clumsy phrasing and missing words.'),
]

NAV = '''<nav aria-label="Main"><div>
  <a class="logo" href="index.html"><span>WordCounter<b>Pro</b></span><small data-i18n="brand.tagline">Every Word Counts</small></a>
  <button id="navtoggle" aria-expanded="false" aria-controls="navlinks" data-i18n="nav.menu">Menu</button>
  <div class="navlinks" id="navlinks">
    <a href="index.html" data-i18n="nav.home">Home</a>
    <div class="menu" id="toolsmenu"><button id="toolsnav" aria-haspopup="true"><span data-i18n="nav.tools">Tools</span> ▾</button>
      <ul>
        <li><a href="index.html#editor" data-focus-editor data-i18n="tool.counter">Word &amp; character counter</a></li>
        <li><a href="keyword-density-analyzer.html" data-i18n="tool.keyword">Keyword density</a></li>
        <li><a href="readability-score-calculator.html" data-i18n="tool.readability">Readability score</a></li>
        <li><a href="syllable-counter.html" data-i18n="tool.syllable">Character &amp; syllable counter</a></li>
        <li><a href="case-converter.html" data-i18n="tool.case">Case &amp; text cleaner</a></li>
        <li><a href="text-cleaner.html" data-i18n="tool.cleaner">Text cleaner</a></li>
        <li><a href="tools.html" data-i18n="tool.all">All tools</a></li>
      </ul></div>
    <a href="blog.html" data-i18n="nav.blog">Blog</a>
    <div class="menu" id="moremenu"><button id="morenav" aria-haspopup="true"><span data-i18n="nav.more">More</span> ▾</button>
      <ul>
        <li><a href="index.html#how" data-i18n="nav.how">How it works</a></li>
        <li><a href="about.html" data-i18n="nav.about">About us</a></li>
        <li><a href="contact.html" data-i18n="nav.contact">Contact</a></li>
        <li><a href="contact.html?type=bug" data-i18n="nav.bug">Report a bug</a></li>
        <li><a href="privacy.html" data-i18n="nav.privacy">Privacy policy</a></li>
        <li><a href="terms.html" data-i18n="nav.terms">Terms of use</a></li>
        <li><a href="sitemap.html" data-i18n="nav.sitemap">Sitemap</a></li>
      </ul>
    </div>
  </div>
</div></nav>'''

FOOTER = '''<footer data-i18n-region="footer"><div>
  <section><p class="fh">WordCounterPro</p><p data-i18n="footer.tagline">A free, private word counter that runs in your browser.</p><p>&copy; <span data-year>2026</span> WordCounterPro.</p></section>
  <section><p class="fh" data-i18n="footer.links">Links</p><span class="fl"><a href="about.html" data-i18n="footer.about">about us</a> | <a href="sitemap.html" data-i18n="footer.sitemap">sitemap</a> | <a href="terms.html" data-i18n="footer.terms">terms of use</a> | <a href="privacy.html" data-i18n="footer.privacy">privacy policy</a> | <a href="contact.html" data-i18n="footer.contact">contact</a> | <a href="contact.html?type=bug" data-i18n="footer.bug">report a bug</a> | <a href="tools.html" data-i18n="footer.tools">more tools</a></span></section>
</div></footer>'''

HEAD = '''<!DOCTYPE html>
<html lang="en" dir="ltr">
<head>
<script async src="https://www.googletagmanager.com/gtm.js?id=GTM-5SLD3JFK"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){{dataLayer.push(arguments);}}
  gtag('js', new Date());
</script>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{description}">
<link rel="canonical" href="{canonical}">
{alternates}
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='14' fill='%2314213d'/%3E%3Ctext x='32' y='45' font-size='34' font-weight='700' text-anchor='middle' fill='%23f2a900' font-family='Georgia,serif'%3EW%3C/text%3E%3C/svg%3E">
<meta name="theme-color" content="#14213d">
<meta name="robots" content="index, follow, max-image-preview:large">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{description}">
<meta property="og:type" content="website">
<meta property="og:url" content="{canonical}">
<meta property="og:site_name" content="WordCounterPro">
<meta name="twitter:card" content="summary">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{description}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Newsreader:opsz,wght@6..72,400;6..72,600&family=Instrument+Sans:wght@400;500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="assets/style.css">
<script src="assets/i18n-languages.js"></script>
<script src="assets/i18n.js"></script>
<script src="assets/site.js"></script>
{jsonld}
<script data-goatcounter="https://wordcounterpro.goatcounter.com/count"
        async src="//gc.zgo.at/count.js"></script>
<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-5783852883880667"
     crossorigin="anonymous"></script>
</head>'''


def read(path):
    with open(path, encoding='utf-8', newline='') as handle:
        return handle.read()


def write(path, text):
    with open(path, 'w', encoding='utf-8', newline='') as handle:
        handle.write(text)


def head_alternates(name):
    """The hreflang block for a generated page, from the same source as the sitemap."""
    return build_sitemap.alternate_block(name, build_sitemap.available_languages(name[:-5]))


def text_of(fragment):
    fragment = re.sub(r'<[^>]+>', '', fragment)
    return re.sub(r'\s+', ' ', html.unescape(fragment)).strip()


# Reading time, in whole minutes, at the speed the word counter uses.
WPM = 238


def reading_minutes(source):
    """Visible words in the article, divided by the site's 238 words per minute."""
    body = re.search(r'<article\b.*?</article>', source, re.S)
    fragment = body.group(0) if body else source.split('<main', 1)[-1]
    fragment = re.sub(r'<p class="meta">.*?</p>', ' ', fragment, flags=re.S)
    fragment = re.sub(r'<section class="card prose" style="margin-top:18px">.*?</section>', ' ',
                      fragment, flags=re.S)
    count = len([word for word in text_of(fragment).split() if re.search(r'\w', word)])
    return max(1, int(math.ceil(count / float(WPM))))


def articles():
    out = []
    for name in sorted(os.listdir(ROOT)):
        if not name.endswith('.html'):
            continue
        source = read(os.path.join(ROOT, name))
        if 'BlogPosting' not in source and '"@type":"Article"' not in source and '"@type": "Article"' not in source:
            continue
        title_match = re.search(r'<h1[^>]*>(.*?)</h1>', source, re.S)
        desc = re.search(r'<meta name="description" content="(.*?)"', source, re.S)
        date = re.search(r'"datePublished":\s*"([\d-]+)"', source) or re.search(r'Published (\w+ \d{1,2}, \d{4})', source)
        if not title_match:
            continue
        reading = re.search(r'<p class="(?:byline|meta)">(?:(?!</p>).)*?(\d+)\s*min read</p>',
                            source, re.S)
        date_value = date.group(1) if date else '2026-11-13'
        if len(date_value) > 10:
            import datetime as _dt
            try:
                date_value = _dt.datetime.strptime(date_value, '%B %d, %Y').date().isoformat()
            except ValueError:
                date_value = '2026-11-13'
        out.append({
            'file': name,
            'title': text_of(title_match.group(1)),
            'description': text_of(desc.group(1)) if desc else '',
            'date': date_value,
            'minutes': reading.group(1) if reading else str(reading_minutes(source)),
        })
    out.sort(key=lambda item: (item['date'], item['file']), reverse=True)
    return out


def blog_page():
    posts = articles()
    canonical = BASE + 'blog.html'
    title = 'Writing Guides and Word Count Tips – WordCounterPro Blog'
    description = ('Practical guides on word counts, word limits, readability, editing and SEO copywriting, '
                   'all using the free WordCounterPro tools.')
    cards = []
    for post in posts:
        nice = nice_date(post['date'])
        cards.append(
            '  <div class="post">\n'
            '    <h2><a href="%s">%s</a></h2>\n'
            '    <p class="meta">By Kent Williams · <time datetime="%s">%s</time> · %s min read</p>\n'
            '    <p>%s</p>\n'
            '  </div>' % (post['file'], html.escape(post['title']), post['date'], nice,
                          post['minutes'], html.escape(post['description'])))
    jsonld = [
        {"@context": "https://schema.org", "@type": "Blog",
         "name": "WordCounterPro Blog", "url": canonical,
         "description": description, "inLanguage": "en",
         "publisher": {"@type": "Organization", "name": "WordCounterPro"}},
        {"@context": "https://schema.org", "@type": "ItemList",
         "itemListElement": [
             {"@type": "ListItem", "position": index + 1, "url": BASE + post['file'], "name": post['title']}
             for index, post in enumerate(posts)]},
        {"@context": "https://schema.org", "@type": "BreadcrumbList",
         "itemListElement": [
             {"@type": "ListItem", "position": 1, "name": "WordCounterPro", "item": BASE},
             {"@type": "ListItem", "position": 2, "name": "Blog", "item": canonical}]},
    ]
    blocks = '\n'.join('<script type="application/ld+json">%s</script>' % json.dumps(block)
                       for block in jsonld)
    return HEAD.format(title=title, description=description, canonical=canonical,
                       alternates=head_alternates('blog.html'), jsonld=blocks) + '''
<body>
<a class="skip" href="#main" data-i18n="ui.skip">Skip to content</a>
''' + NAV + '''

<main class="wrap" id="main" data-i18n-region="main">
  <div class="intro">
    <h1>Writing guides</h1>
    <p>Practical guides on word counts, word limits, readability and editing, written for the tools on this site. Every guide is free to read and links to the tool you need.</p>
  </div>
  <div class="adslot" data-slot="inarticle" aria-label="Advertisement"><small data-i18n="ui.advertisement">Advertisement</small></div>
  <div class="card" style="padding:22px">
''' + '\n'.join(cards) + '''
  </div>
  <section class="card prose" style="margin-top:18px">
    <h2>Where to start</h2>
    <p>If you are checking a limit right now, open the <a href="index.html">word counter</a> and paste your text. If you are editing, the <a href="blog-cutting-word-limits.html">guide to cutting a draft to a word limit</a> walks through the cuts that save the most words. For search and social copy, <a href="character-limits-for-social-media-and-ads.html">character limits for social media, ads and search snippets</a> has the numbers in one table.</p>
    <p>All guides are written by Kent Williams and checked against the tools on this site.</p>
  </section>
</main>

''' + FOOTER + '''
</body>
</html>
'''


def tools_page():
    canonical = BASE + 'tools.html'
    title = 'All Free Writing Tools – WordCounterPro'
    description = ('Browse free WordCounterPro tools: word and character counter, keyword density, '
                   'readability, syllables, manuscript length, case, cleaning, goals and voice.')
    items = '\n'.join(
        '    <a href="%s"><strong>%s</strong><span>%s</span></a>' % (href, html.escape(name), html.escape(desc))
        for href, name, desc in TOOLS)
    jsonld = [
        {"@context": "https://schema.org", "@type": "CollectionPage",
         "name": title, "url": canonical, "description": description, "inLanguage": "en"},
        {"@context": "https://schema.org", "@type": "ItemList",
         "itemListElement": [
             {"@type": "ListItem", "position": index + 1,
              "url": BASE if href == 'index.html' else BASE + href, "name": name}
             for index, (href, name, _) in enumerate(TOOLS)]},
        {"@context": "https://schema.org", "@type": "BreadcrumbList",
         "itemListElement": [
             {"@type": "ListItem", "position": 1, "name": "WordCounterPro", "item": BASE},
             {"@type": "ListItem", "position": 2, "name": "All tools", "item": canonical}]},
        {"@context": "https://schema.org", "@type": "FAQPage", "inLanguage": "en",
         "mainEntity": [
             {"@type": "Question", "name": "Are these tools free?",
              "acceptedAnswer": {"@type": "Answer", "text": "Yes. There is no account, no trial and no payment. The site is funded by advertising, which never reads your text."}},
             {"@type": "Question", "name": "Is my text uploaded or stored?",
              "acceptedAnswer": {"@type": "Answer", "text": "No. Every tool runs in your browser. Only the main word counter can save documents, and only in your browser's local storage, on your device."}},
             {"@type": "Question", "name": "Which tool should I use to check a word limit?",
              "acceptedAnswer": {"@type": "Answer", "text": "The word counter for words and characters, or the manuscript length converter when you need pages, reading time or speaking time from a word count."}},
             {"@type": "Question", "name": "Why do two counters disagree about the same text?",
              "acceptedAnswer": {"@type": "Answer", "text": "There is no official definition of a word. Hyphenated terms, apostrophes, numbers and emoji are handled differently by different tools. When a submission system gives you a number, trust that system."}},
             {"@type": "Question", "name": "Do the tools work on a phone?",
              "acceptedAnswer": {"@type": "Answer", "text": "Yes, every page is responsive. Reading aloud and voice typing depend on the browser; Chrome, Edge and Safari support them, and Firefox does not support speech recognition."}}
         ]},
    ]
    blocks = '\n'.join('<script type="application/ld+json">%s</script>' % json.dumps(block)
                       for block in jsonld)
    return HEAD.format(title=title, description=description, canonical=canonical,
                       alternates=head_alternates('tools.html'), jsonld=blocks) + '''
<body>
<a class="skip" href="#main" data-i18n="ui.skip">Skip to content</a>
''' + NAV + '''

<main class="wrap" id="main" data-i18n-region="main">
  <div class="intro">
    <h1>All tools</h1>
    <p>Every tool runs in your browser and asks for no account. Choose one to open it; your text is never uploaded.</p>
  </div>
  <section class="card" style="padding:22px">
    <div class="cards">
''' + items + '''
    </div>
  </section>
  <div class="adslot" data-slot="inarticle" aria-label="Advertisement"><small data-i18n="ui.advertisement">Advertisement</small></div>
  <section class="card prose" style="margin-top:18px">
    <h2>Handy length limits</h2>
    <div class="tablewrap"><table><thead><tr><th>Where</th><th>Typical limit</th></tr></thead><tbody><tr><td>X (Twitter) post, standard accounts</td><td>280 characters</td></tr><tr><td>Instagram caption</td><td>2,200 characters</td></tr><tr><td>LinkedIn post</td><td>3,000 characters</td></tr><tr><td>YouTube video title</td><td>100 characters</td></tr><tr><td>SMS text message (basic GSM characters)</td><td>160 characters per message</td></tr><tr><td>Page title (SEO)</td><td>about 50–60 characters before it may be cut off</td></tr><tr><td>Meta description (SEO)</td><td>about 150–160 characters before it may be cut off</td></tr><tr><td>Common application essay</td><td>250–650 words, depending on the prompt</td></tr></tbody></table></div>
    <p class="meta">Platforms change these numbers from time to time, so check the current rules before you publish.</p>
    <h2>Which tool should I use?</h2>
    <p>For a quick count, use the <a href="index.html">word counter</a>. To check whether a page repeats one phrase too often, use the <a href="keyword-density-analyzer.html">keyword density analyzer</a>. To see whether the writing is too dense for its audience, use the <a href="readability-score-calculator.html">readability calculator</a>. Catch accidental capitals and stray formatting first with the <a href="text-cleaner.html">text cleaner</a> and the <a href="case-converter.html">case converter</a>.</p>
    <h3>A sensible order to use them</h3>
    <p>The tools work better in a sequence than one at a time. Clean the text first with the <a href="text-cleaner.html">text cleaner</a>: stray line breaks and doubled spaces inflate the character count and make every figure after it look worse than it is. Fix capitals next with the <a href="case-converter.html">case converter</a>, because a heading typed in capitals changes how the page reads and how a syllable count comes out. Only then measure — the <a href="index.html">word counter</a> for length and reading time, the <a href="readability-score-calculator.html">readability calculator</a> for grade level, the <a href="keyword-density-analyzer.html">keyword density analyzer</a> for repetition. Finish with the <a href="voice-proofreader.html">voice proofreader</a>, which catches the missing word that no count will ever find.</p>
    <h3>Which number each tool gives you</h3>
    <p>Three different numbers get used as if they were the same thing. A word count answers “will this fit the brief?”. A character count answers “will this fit the box?”. A syllable count answers “how hard is this to read?”. A page can pass the first, fail the second and still be perfectly clear, so check the number the limit actually enforces rather than the one that is easiest to find.</p>
    <h2>What every tool has in common</h2>
    <p>Every page on this site is a single HTML file with a little JavaScript behind it. There is no account, no upload and no server doing the work, so the tools behave the same on a locked-down work laptop as on a phone. Nothing you paste is stored unless you use auto-save in the main counter, and that storage is your own browser’s local storage on your own device. The counts are estimates in the sense that every count is: “don’t” can be one word or two depending on the tool, and syllable counts vary with accent.</p>
    <p>The goal is not to hit a score. It is to answer one specific question about one specific draft — how long is this, how readable is this, how repetitive is this — and then get back to writing.</p>
    <h2>Frequently asked questions</h2>
    <h3>Are these tools free?</h3>
    <p>Yes. There is no account, no trial and no payment. The site is funded by advertising, which never reads your text.</p>
    <h3>Is my text uploaded or stored?</h3>
    <p>No. Every tool runs in your browser. Only the main word counter can save documents, and only in your browser’s local storage, on your device.</p>
    <h3>Which tool should I use to check a word limit?</h3>
    <p>The <a href="index.html">word counter</a> for words and characters, or the <a href="manuscript-length-converter.html">manuscript length converter</a> when you need pages, reading time or speaking time from a word count.</p>
    <h3>Why do two counters disagree about the same text?</h3>
    <p>There is no official definition of a word. Hyphenated terms, apostrophes, numbers and emoji are handled differently by different tools. When a submission system gives you a number, trust that system.</p>
    <h3>Do the tools work on a phone?</h3>
    <p>Yes, every page is responsive. Reading aloud and voice typing depend on the browser: Chrome, Edge and Safari support them, and Firefox does not support speech recognition.</p>
  </section>
</main>

''' + FOOTER + '''
</body>
</html>
'''


def sitemap_page():
    canonical = BASE + 'sitemap.html'
    title = 'Sitemap – Every Page on WordCounterPro'
    description = ('Every page on WordCounterPro: the word counter, all writing tools, the blog, '
                   'and the about, contact, privacy and terms pages.')
    groups = [
        ('Main pages', ['index.html', 'tools.html', 'blog.html', 'about.html', 'contact.html',
                        'privacy.html', 'terms.html', 'sitemap.html']),
        ('Writing tools', [href for href, _, _ in TOOLS]),
        ('Guides and articles', [item['file'] for item in articles()]),
    ]
    sections = []
    for heading, files in groups:
        rows = []
        for name in files:
            source = read(os.path.join(ROOT, name))
            match = re.search(r'<h1[^>]*>(.*?)</h1>', source, re.S)
            label = text_of(match.group(1)) if match else name
            rows.append('      <li><a href="%s">%s</a></li>' % (name, html.escape(label)))
        sections.append('    <h2>%s</h2>\n    <ul>\n%s\n    </ul>' % (heading, '\n'.join(rows)))
    jsonld = [
        {"@context": "https://schema.org", "@type": "WebPage", "name": title,
         "url": canonical, "description": description, "inLanguage": "en"},
        {"@context": "https://schema.org", "@type": "BreadcrumbList",
         "itemListElement": [
             {"@type": "ListItem", "position": 1, "name": "WordCounterPro", "item": BASE},
             {"@type": "ListItem", "position": 2, "name": "Sitemap", "item": canonical}]},
    ]
    blocks = '\n'.join('<script type="application/ld+json">%s</script>' % json.dumps(block) for block in jsonld)
    return HEAD.format(title=title, description=description, canonical=canonical,
                       alternates=head_alternates('sitemap.html'), jsonld=blocks) + """
<body>
<a class="skip" href="#main" data-i18n="ui.skip">Skip to content</a>
""" + NAV + """

<main class="wrap" id="main" data-i18n-region="main">
  <div class="intro">
    <h1>Sitemap</h1>
    <p>Every public page on WordCounterPro. Search engines can also read <a href="sitemap.xml">sitemap.xml</a>.</p>
  </div>
  <section class="card prose">
""" + '\n'.join(sections) + """
  </section>
</main>

""" + FOOTER + """
</body>
</html>
"""


def nice_date(value):
    import datetime
    try:
        date = datetime.date.fromisoformat(value)
    except ValueError:
        return value
    return '%s %d, %d' % (date.strftime('%B'), date.day, date.year)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    stale = []
    for name, builder in (('blog.html', blog_page), ('tools.html', tools_page), ('sitemap.html', sitemap_page)):
        path = os.path.join(ROOT, name)
        content = builder()
        current = read(path) if os.path.exists(path) else ''
        if content != current:
            if args.check:
                stale.append(name)
            else:
                write(path, content)
    if stale:
        print('STALE: ' + ', '.join(stale))
        sys.exit(1)
    print('indexes are up to date (%d articles)' % len(articles()))


if __name__ == '__main__':
    main()
