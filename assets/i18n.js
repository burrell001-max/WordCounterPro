/* ============================================================
   WordCounterPro language layer
   ------------------------------------------------------------
   English markup is the source. A translated page pack lives at
   i18n/pages/<page>.<lang>.json and is fetched only when that page is
   opened in a language other than English. Shared UI labels live in
   i18n/chrome.<lang>.json, which is fetched once per language.

   Nothing is fetched for English. The chosen language survives reloads
   (?lang= first, then localStorage) and is carried on internal links.
   Arabic switches the document to dir="rtl".

   Load this in <head>, before app.js, so the document language and the
   "still loading" guard are set before the first paint.
   ============================================================ */
(function () {
  'use strict';

  var KEY = 'wcp-lang';
  var RTL = ['ar', 'fa', 'he', 'ur'];
  var LANGS = [
    { code: 'en', name: 'English', label: 'English' },
    { code: 'es', name: 'Español', label: 'Spanish' },
    { code: 'fr', name: 'Français', label: 'French' },
    { code: 'de', name: 'Deutsch', label: 'German' },
    { code: 'pt', name: 'Português', label: 'Portuguese' },
    { code: 'it', name: 'Italiano', label: 'Italian' },
    { code: 'nl', name: 'Nederlands', label: 'Dutch' },
    { code: 'ja', name: '日本語', label: 'Japanese' },
    { code: 'ko', name: '한국어', label: 'Korean' },
    { code: 'ar', name: 'العربية', label: 'Arabic' }
  ];

  /* i18n-languages.js lists the languages with a complete pack set, so a
     half-translated language is never offered or advertised. */
  if (window.I18N_AVAILABLE && window.I18N_AVAILABLE.length) {
    var ready = window.I18N_AVAILABLE;
    LANGS = LANGS.filter(function (l) { return ready.indexOf(l.code) >= 0; });
  }
  if (!LANGS.length) LANGS = [{ code: 'en', name: 'English', label: 'English' }];

  function hasCode(code) {
    for (var i = 0; i < LANGS.length; i++) if (LANGS[i].code === code) return true;
    return false;
  }
  function isRtl(code) { return RTL.indexOf(code) >= 0; }

  function pick() {
    var q = null;
    try { q = new URLSearchParams(location.search).get('lang'); } catch (e) { /* old browser */ }
    if (q && hasCode(q)) return q;
    try {
      var saved = localStorage.getItem(KEY);
      if (saved && hasCode(saved)) return saved;
    } catch (e) { /* private mode */ }
    return 'en';
  }

  var lang = pick();
  var slug = (location.pathname.split('/').pop() || 'index.html').replace(/\.html$/i, '') || 'index';
  var pack = null;
  var chrome = null;
  var byEnglish = {};      /* English label -> translated label, for app.js output */
  var captured = [];       /* region elements and their English HTML */
  var metaEN = null;
  var canonicalEN = '';
  var select = null;
  var ticket = 0;

  function qsa(sel, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(sel));
  }
  function metaContent(sel) {
    var el = document.querySelector(sel);
    return el ? el.getAttribute('content') || '' : '';
  }
  function setMeta(sel, value) {
    if (value == null || value === '') return;
    var el = document.querySelector(sel);
    if (el) el.setAttribute('content', value);
  }

  /* ---------- boot, before the body is parsed ---------- */
  function setDocLanguage(code) {
    var root = document.documentElement;
    root.setAttribute('lang', code);
    root.setAttribute('dir', isRtl(code) ? 'rtl' : 'ltr');
  }

  setDocLanguage(lang);
  if (lang !== 'en') document.documentElement.setAttribute('data-i18n', 'pending');
  try { localStorage.setItem(KEY, lang); } catch (e) { /* private mode */ }

  /* ---------- URL helpers ---------- */
  function langUrl(code) {
    var href = canonicalEN || location.href;
    try {
      var url = new URL(href);
      url.hash = '';
      if (code === 'en') {
        url.searchParams.delete('lang');
      } else {
        url.searchParams.set('lang', code);
      }
      return url.toString();
    } catch (e) { return null; }
  }

  function canonicalFor(code) {
    if (code === 'en') return canonicalEN || null;
    var url = langUrl(code);
    return url;
  }

  function syncAddressBar() {
    try {
      var url = new URL(location.href);
      url.hash = '';
      if (lang === 'en') url.searchParams.delete('lang');
      else url.searchParams.set('lang', lang);
      history.replaceState(null, '', url.toString() + location.hash);
    } catch (e) { /* file:// */ }
  }

  function internalUrl(href) {
    if (!href || href.charAt(0) === '#' || /^(mailto:|tel:|javascript:|data:)/i.test(href)) return null;
    var url;
    try { url = new URL(href, location.href); } catch (e) { return null; }
    if (url.origin !== location.origin) return null;
    if (!/\.html?$/i.test(url.pathname) && url.pathname.indexOf('/WordCounterPro/') !== 0) return null;
    if (/\.(css|js|json|xml|txt|png|jpg|svg|ico|pdf)$/i.test(url.pathname)) return null;
    return url;
  }

  function withLang(href) {
    var url = internalUrl(href);
    if (!url) return href;
    if (lang === 'en') url.searchParams.delete('lang');
    else url.searchParams.set('lang', lang);
    return url.pathname + url.search + url.hash;
  }

  function localiseLinks() {
    qsa('a[href]').forEach(function (a) {
      var raw = a.getAttribute('href');
      var next = withLang(raw);
      if (next !== raw) a.setAttribute('href', next);
    });
  }

  /* ---------- head metadata ---------- */
  function applyAlternates() {
    /* A noindex page (404) has no alternates to advertise. */
    if (/\bnoindex\b/i.test(metaContent('meta[name="robots"]'))) return;
    qsa('link[rel="alternate"][hreflang]').forEach(function (el) {
      el.parentNode.removeChild(el);
    });
    var anchor = document.querySelector('link[rel="canonical"]');
    var parent = anchor ? anchor.parentNode : document.head;
    var after = anchor ? anchor.nextSibling : null;
    LANGS.forEach(function (item) {
      var href = langUrl(item.code);
      if (!href) return;
      var link = document.createElement('link');
      link.rel = 'alternate';
      link.hreflang = item.code;
      link.href = href;
      if (after && after.parentNode === parent) parent.insertBefore(link, after);
      else parent.appendChild(link);
    });
    var fallback = langUrl('en');
    if (fallback) {
      var x = document.createElement('link');
      x.rel = 'alternate';
      x.hreflang = 'x-default';
      x.href = fallback;
      parent.appendChild(x);
    }
  }

  function applyJsonLd(ld) {
    qsa('script[type="application/ld+json"]').forEach(function (node) {
      var data;
      try { data = JSON.parse(node.textContent); } catch (e) { return; }
      function walk(value) {
        if (value && typeof value === 'object') {
          if (Array.isArray(value)) return value.map(walk);
          var out = {};
          Object.keys(value).forEach(function (key) {
            if (key === 'inLanguage') out[key] = lang;
            else out[key] = walk(value[key]);
          });
          return out;
        }
        if (typeof value === 'string' && ld && Object.prototype.hasOwnProperty.call(ld, value)) {
          return ld[value];
        }
        return value;
      }
      try { node.textContent = JSON.stringify(walk(data)); } catch (e) { /* keep source */ }
    });
  }

  function applyMeta() {
    var m = (pack && pack.meta) || {};
    var src = metaEN || {};
    document.title = m.title || src.title || document.title;
    setMeta('meta[name="description"]', m.description || src.description);
    setMeta('meta[property="og:title"]', m.ogTitle || m.title || src.ogTitle);
    setMeta('meta[property="og:description"]', m.ogDescription || m.description || src.ogDescription);
    setMeta('meta[name="twitter:title"]', m.twitterTitle || m.ogTitle || m.title || src.twitterTitle);
    setMeta('meta[name="twitter:description"]', m.twitterDescription || m.ogDescription || m.description || src.twitterDescription);
    var canonical = canonicalFor(lang);
    if (canonical) {
      var link = document.querySelector('link[rel="canonical"]');
      if (link) link.setAttribute('href', canonical);
      setMeta('meta[property="og:url"]', canonical);
    }
    applyAlternates();
  }

  /* ---------- regions and labels ---------- */
  function captureRegions() {
    captured = qsa('[data-i18n-region]').map(function (el) {
      return { sel: el.getAttribute('data-i18n-region'), el: el, html: el.innerHTML };
    });
  }

  function applyRegions() {
    var sections = (pack && pack.sections) || [];
    captured.forEach(function (item) {
      var hit = null;
      for (var i = 0; i < sections.length; i++) {
        if (sections[i].sel === item.sel) { hit = sections[i]; break; }
      }
      item.el.innerHTML = hit ? hit.html : item.html;
    });
  }

  function applyLabels() {
    if (!chrome) return;
    qsa('[data-i18n]').forEach(function (el) {
      if (el.hasAttribute('data-i18n-region')) return;
      var key = el.getAttribute('data-i18n');
      var value = chrome[key];
      if (value != null && el.textContent !== value) el.textContent = value;
    });
    [['data-i18n-placeholder', 'placeholder'], ['data-i18n-aria-label', 'aria-label'],
     ['data-i18n-title', 'title'], ['data-i18n-alt', 'alt'], ['data-i18n-tip', 'data-tip']]
      .forEach(function (pair) {
        qsa('[' + pair[0] + ']').forEach(function (el) {
          var value = chrome[el.getAttribute(pair[0])];
          if (value != null) el.setAttribute(pair[1], value);
        });
      });
    /* Optgroups / options that carry a key rather than text. */
    qsa('option[data-i18n]').forEach(function (el) {
      var value = chrome[el.getAttribute('data-i18n')];
      if (value != null) el.textContent = value;
    });
  }

  /* app.js writes English labels after load (Details rows, dialogs, status
     messages). Translate those text nodes in place from the shared label
     dictionary, without touching the editor or the visitor's text. */
  var DYN_ROOTS = '#details, .foot, dialog, #msg, #savestat, .tools, .docbar, .box h2, .seg, .ttstats, main';
  function insideEditor(node) {
    var el = node && node.parentElement;
    if (!el || !el.closest) return true;
    return !!el.closest('textarea, input, script, style, #t, [contenteditable="true"]');
  }
  function translateNode(node) {
    if (!node || node.nodeType !== 3) return;
    if (insideEditor(node)) return;
    var raw = node.nodeValue;
    var text = raw.trim();
    if (!text || text.length > 120) return;
    var hit = byEnglish[text];
    if (!hit) return;
    var start = raw.indexOf(text);
    node.nodeValue = raw.slice(0, start) + hit + raw.slice(start + text.length);
  }
  function translateSubtree(root) {
    if (!root || !Object.keys(byEnglish).length) return;
    if (root.nodeType === 3) { translateNode(root); return; }
    if (root.nodeType !== 1) return;
    if (root.matches && root.matches('textarea, input, script, style, #t')) return;
    var walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
    var nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);
    nodes.forEach(translateNode);
  }
  function observeDynamic() {
    qsa(DYN_ROOTS).forEach(function (root) { translateSubtree(root); });
    if (!window.MutationObserver) return;
    var observer = new MutationObserver(function (records) {
      records.forEach(function (record) {
        if (record.type === 'characterData') translateNode(record.target);
        else Array.prototype.forEach.call(record.addedNodes, function (n) {
          if (n.nodeType === 1 && !n.matches('textarea, input, script, style')) translateSubtree(n);
          else if (n.nodeType === 3) translateNode(n);
        });
      });
    });
    qsa(DYN_ROOTS).forEach(function (root) {
      observer.observe(root, { childList: true, characterData: true, subtree: true });
    });
  }

  /* ---------- language switcher ---------- */
  function buildSwitcher() {
    var wrap = document.createElement('span');
    wrap.className = 'langswitch';
    var label = document.createElement('label');
    label.className = 'visually-hidden';
    label.setAttribute('for', 'langSelect');
    label.textContent = (chrome && chrome['ui.language']) || 'Language';
    var sel = document.createElement('select');
    sel.id = 'langSelect';
    sel.setAttribute('aria-label', (chrome && chrome['ui.language']) || 'Language');
    LANGS.forEach(function (item) {
      var option = document.createElement('option');
      option.value = item.code;
      option.textContent = item.name;
      option.setAttribute('lang', item.code);
      sel.appendChild(option);
    });
    sel.value = lang;
    sel.addEventListener('change', function () {
      choose(this.value);
    });
    wrap.appendChild(label);
    wrap.appendChild(sel);
    return { wrap: wrap, sel: sel };
  }

  function ensureSwitcher() {
    var existing = document.querySelector('.langswitch select#langSelect');
    if (existing && document.contains(existing)) {
      select = existing;
      select.value = lang;
      var label = existing.parentNode.querySelector('label.visually-hidden');
      if (label) label.textContent = (chrome && chrome['ui.language']) || 'Language';
      return;
    }
    var built = buildSwitcher();
    select = built.sel;
    var host = document.querySelector('#navlinks') || document.querySelector('nav > div') || document.querySelector('nav');
    if (host) host.appendChild(built.wrap);
    else if (document.body) document.body.appendChild(built.wrap);
  }

  function choose(code) {
    if (!hasCode(code)) return;
    lang = code;
    setDocLanguage(code);
    try { localStorage.setItem(KEY, code); } catch (e) { /* private mode */ }
    syncAddressBar();
    if (code === 'en') {
      restoreEnglish();
      return;
    }
    var mine = ++ticket;
    loadLanguage(code, function () {
      if (mine !== ticket || lang !== code) return;
      apply();
    });
  }

  function restoreEnglish() {
    captured.forEach(function (item) { item.el.innerHTML = item.html; });
    document.title = (metaEN && metaEN.title) || document.title;
    if (metaEN) {
      setMeta('meta[name="description"]', metaEN.description);
      setMeta('meta[property="og:title"]', metaEN.ogTitle);
      setMeta('meta[property="og:description"]', metaEN.ogDescription);
      setMeta('meta[name="twitter:title"]', metaEN.twitterTitle);
      setMeta('meta[name="twitter:description"]', metaEN.twitterDescription);
    }
    var canonical = document.querySelector('link[rel="canonical"]');
    if (canonical && canonicalEN) canonical.setAttribute('href', canonicalEN);
    setMeta('meta[property="og:url"]', canonicalEN);
    applyAlternates();
    applyJsonLd(null);
    ensureSwitcher();
    localiseLinks();
    document.documentElement.removeAttribute('data-i18n');
  }

  /* ---------- loading ---------- */
  function fetchJson(path, done) {
    var xhr = new XMLHttpRequest();
    xhr.open('GET', path, true);
    xhr.onreadystatechange = function () {
      if (xhr.readyState !== 4) return;
      var data = null;
      if (xhr.status === 200 || xhr.status === 0) {
        try { data = JSON.parse(xhr.responseText); } catch (e) { data = null; }
      }
      done(data);
    };
    xhr.onerror = function () { done(null); };
    xhr.send();
  }

  function loadLanguage(code, done) {
    var pending = 2;
    function step() { if (--pending === 0) done(); }
    fetchJson('i18n/pages/' + slug + '.' + code + '.json', function (data) {
      pack = data;
      step();
    });
    fetchJson('i18n/chrome.' + code + '.json', function (data) {
      chrome = data;
      byEnglish = {};
      if (data) {
        Object.keys(data).forEach(function (key) {
          if (key.indexOf('en.') === 0) byEnglish[key.slice(3)] = data[key];
        });
      }
      step();
    });
  }

  function apply() {
    setDocLanguage(lang);
    captureRegions();
    applyRegions();
    if (!chrome) {
      /* No labels yet: still swap the prose and metadata we do have. */
    }
    applyLabels();
    applyMeta();
    applyJsonLd(pack && pack.ld);
    ensureSwitcher();
    localiseLinks();
    observeDynamic();
    document.documentElement.removeAttribute('data-i18n');
    document.dispatchEvent(new CustomEvent('wcplang', { detail: { lang: lang } }));
  }

  /* ---------- start ---------- */
  function start() {
    canonicalEN = (document.querySelector('link[rel="canonical"]') || {}).href || '';
    metaEN = {
      title: document.title,
      description: metaContent('meta[name="description"]'),
      ogTitle: metaContent('meta[property="og:title"]'),
      ogDescription: metaContent('meta[property="og:description"]'),
      twitterTitle: metaContent('meta[name="twitter:title"]'),
      twitterDescription: metaContent('meta[name="twitter:description"]')
    };
    captureRegions();
    ensureSwitcher();
    syncAddressBar();
    localiseLinks();
    if (lang === 'en') {
      document.documentElement.removeAttribute('data-i18n');
      ensureSwitcher();
      return;
    }
    var settled = false;
    function finish() {
      if (settled) return;
      settled = true;
      apply();
    }
    loadLanguage(lang, finish);
    /* Never leave the page hidden if a pack cannot be fetched. */
    setTimeout(function () {
      if (!settled) { settled = true; apply(); }
    }, 6000);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }

  window.WCP_I18N = {
    get lang() { return lang; },
    languages: LANGS,
    choose: choose,
    on: function (fn) { document.addEventListener('wcplang', fn); }
  };
})();
