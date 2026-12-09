/* ---- Cookieless usage counter: event name, page and calculator only. No identifier, no inputs. See /privacy. ---- */
window.track = function (name, extra, leaving) {
  try {
    if (navigator.doNotTrack === '1' || window.doNotTrack === '1' || navigator.globalPrivacyControl) return;
    const body = JSON.stringify(Object.assign({ name: name, path: location.pathname, calculator: (window._lastCalc && window._lastCalc.calculator) || '',
      source: (sessionStorage.getItem('utm_source') || '').slice(0, 80), lang: document.documentElement.lang === 'ar' ? 'ar' : 'en' }, extra || {}));
    fetch('/api/v1/event', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: body, keepalive: !!leaving, credentials: 'omit' }).then(function (r) { return r.text(); }).catch(function () {});
  } catch (e) {}
};
/* ---- Translation helper: tr() looks up window.I18N (English source -> target), with {} templates ---- */
(function () {
  const cat = window.I18N || {}; const lang = window.LANG || 'en';
  const templates = Object.keys(cat).filter(k => k.includes('{}')).map(k => {
    const parts = k.split('{}').map(p => p.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
    return { re: new RegExp('^' + parts.join('(.+?)') + '$'), out: cat[k] };
  });
  window.tr = function (s) {
    if (lang === 'en' || s === null || s === undefined) return s;
    const str = String(s);
    if (cat[str] !== undefined) return cat[str];
    for (const t of templates) { const m = str.match(t.re); if (m) { let out = t.out; m.slice(1).forEach(g => { out = out.replace('{}', g); }); return out; } }
    return str;
  };
  // On Arabic pages, keep internal links inside /ar/ where an Arabic version exists.
  if (lang === 'ar') document.addEventListener('DOMContentLoaded', () => {
    const ar = new Set(window.AR_PATHS || []);
    document.querySelectorAll('a[href^="/"]').forEach(a => {
      const href = a.getAttribute('href'); if (href.startsWith('/ar') || href.startsWith('/static') || href.startsWith('/api') || href.startsWith('/docs')) return;
      const path = href.split(/[?#]/)[0];
      if (ar.has(path)) a.setAttribute('href', '/ar' + (href === '/' ? '' : href));
    });
  });
})();

/* Shared calculator runtime: serialise the form, POST to the API, render the
   result shell (tiles, review banner, flags, trace, rules). Pages declare a config
   via initCalc(). Accessibility: aria-busy on the form while a request runs,
   aria-live results region, focus moved to results on explicit submit. */
(function () {
  const fmt = (n, cur, dec) => (n === null || n === undefined || n === '') ? '—'
    : (cur ? cur + ' ' : '') + Number(n).toLocaleString('en', { minimumFractionDigits: dec ?? (Number.isInteger(n) ? 0 : 2), maximumFractionDigits: dec ?? 2 });
  const pct = (x) => (x === null || x === undefined) ? '—' : (x * 100).toFixed(2) + '%';
  const esc = (s) => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const L = { verified: 'Verified', verified_secondary: 'Verified against practitioner sources', pending_verification: 'Pending verification', draft_law: 'Includes draft law' };
  const labels = new Proxy(L, { get: (o, k) => window.tr(o[k]) });

  function serialise(form) {
    const data = {};
    for (const el of form.elements) {
      if (!el.name || el.disabled) continue;
      if (el.type === 'checkbox') data[el.name] = el.checked;
      else if (el.type === 'number') data[el.name] = el.value === '' ? (el.dataset.nullable ? null : 0) : Number(el.value);
      else data[el.name] = el.value;
    }
    return data;
  }

  function render(res, cfg) {
    const root = document.getElementById('results');
    root.hidden = false;
    const cur = res.currency, dec = res.currency_decimals ?? 2;
    const review = res.outcome === 'REVIEW_REQUIRED';
    root.classList.toggle('review-required', review);

    const badge = document.getElementById('status-badge');
    badge.className = 'badge ' + res.review_status;
    badge.textContent = tr('Rules: ') + (labels[res.review_status] || res.review_status);
    badge.title = 'How well the rules used are confirmed. Separate from whether your facts fit; see the outcome label.';

    const banner = document.getElementById('review-banner');
    if (banner) {
      banner.hidden = !review;
      banner.innerHTML = review ? `<b>${tr('Review required.')}</b><ul>${(res.review_reasons || []).map(r => `<li>${esc(tr(r))}</li>`).join('')}</ul>
        <span class="small">${tr('The figure is greyed so you still see the scale. Confirm the scope in the form, or')} <a href="${esc(cfg.contactUrl || '#')}" target="_blank" rel="noopener">${tr('ask Oblique')}</a>.</span>` : '';
    }
    const outcome = document.getElementById('outcome-label');
    if (outcome) { outcome.textContent = tr(review ? 'Outcome: review required' : 'Outcome: illustrative estimate'); outcome.title = review ? 'Your facts are not yet confirmed to fit this calculator.' : 'Scope confirmed. Still an estimate, not advice.'; }

    const tiles = cfg.tiles(res.outputs, cur, dec).filter(Boolean);
    document.getElementById('tiles').innerHTML = tiles.map((t, i) =>
      `<div class="tile ${i === 0 ? 'hero-tile' : ''}"><div class="k">${esc(tr(t[0]))}</div><div class="v">${esc(tr(t[1]))}</div></div>`).join('');

    if (window.renderDeadlines) window.renderDeadlines(res.deadlines || [], res);
    document.getElementById('flags').innerHTML = (res.flags || []).filter(f => f.code !== 'review_required').map(f =>
      `<div class="flag ${f.severity}"><b>${esc(tr(f.title))}</b>${esc(tr(f.detail))}${f.advisory_hook ? `<span class="hook">→ ${esc(tr(f.advisory_hook))}</span>` : ''}</div>`).join('');

    document.getElementById('trace').innerHTML = (res.trace || []).map(s =>
      `<tr class="${s.kind || ''}"><td>${esc(tr(s.label))}${s.formula ? `<span class="formula">${esc(s.formula)}</span>` : ''}${s.note ? `<span class="formula">${esc(s.note)}</span>` : ''}</td>
       <td class="rid">${esc(s.rule_id || '')}</td><td class="amt">${s.amount === undefined ? '' : (Math.abs(s.amount) <= 1 && !Number.isInteger(s.amount) && s.kind === 'info' ? pct(s.amount) : fmt(s.amount, null, dec))}</td></tr>`).join('');

    document.getElementById('rules').innerHTML = (res.rules || []).map(r =>
      `<li><span class="status-dot ${r.review_status}"></span><b>${esc(r.rule_id)}</b> — ${esc(r.description)}<br>
       <span class="small muted">${tr('Status: ')}${esc(labels[r.review_status] || r.review_status)} · ${tr('Source: ')}${r.source_url ? `<a href="${esc(r.source_url)}" target="_blank" rel="noopener">${esc(r.source_reference)}</a>` : esc(r.source_reference)}
       ${r.effective_from ? ` · Effective ${esc(r.effective_from)}${r.effective_to ? ' to ' + esc(r.effective_to) : ''}` : ''}${r.verification_note ? `<br><em>${esc(r.verification_note)}</em>` : ''}</span></li>`).join('');
    document.getElementById('assumptions').textContent = tr('Assumptions: ') + (res.assumptions || []).map(tr).join(' ');
    document.getElementById('disclaimer').textContent = tr(res.disclaimer || '');
    window.renderNextSteps(res.next_steps || [], window._lastCalc);
    window.renderConfidence(res.confidence);
    root.dataset.json = JSON.stringify(res, null, 2);
    if (cfg._explicit) { root.focus({ preventScroll: window.innerWidth >= 960 }); if (window.innerWidth < 960) root.scrollIntoView({ behavior: 'smooth', block: 'start' }); }
    cfg._explicit = false;
  }

  function readShared() {
    // Inputs travel in the fragment (#...) so they never reach a server; accept legacy ?query links too.
    const h = location.hash.startsWith('#') ? location.hash.slice(1) : '';
    const q = new URLSearchParams(h || location.search);
    return q;
  }
  function prefillFromURL(form, cfg) {
    const q = readShared();
    let any = false;
    for (const el of form.elements) {
      if (!el.name || !q.has(el.name)) continue;
      const v = q.get(el.name); any = true;
      if (el.type === 'checkbox') el.checked = (v === '1' || v === 'true');
      else el.value = v;
    }
    if (cfg.fromShared) any = cfg.fromShared(q, form) || any;
    return any;
  }
  function deepLink(form, cfg) {
    // Encode EVERY named control (including unchecked boxes as 0) so a shared link reproduces the exact facts.
    const q = new URLSearchParams();
    for (const el of form.elements) {
      if (!el.name || el.type === 'hidden' || el.disabled) continue;
      if (el.type === 'checkbox') q.set(el.name, el.checked ? '1' : '0');
      else q.set(el.name, el.value);
    }
    if (cfg.toShared) cfg.toShared(q, form);
    const u = new URL(location.href); u.search = ''; u.hash = q.toString();
    return u.toString();
  }
  function markStale(reason) {
    const root = document.getElementById('results');
    if (!root || root.hidden) return;
    root.classList.add('stale');
    let n = document.getElementById('stale-note');
    if (!n) { n = document.createElement('div'); n.id = 'stale-note'; n.className = 'stale-note'; root.prepend(n); }
    n.innerHTML = `<b>${tr('Showing the previous result.')}</b> ${esc(reason)}`;
  }
  function clearStale() {
    const root = document.getElementById('results'); if (!root) return;
    root.classList.remove('stale'); document.getElementById('stale-note')?.remove();
  }
  let labelSeq = 0;
  function associateLabels(root) {
    // Give every input/select/textarea an id and point its label at it (screen readers, click-to-focus).
    root.querySelectorAll('.field').forEach(f => {
      const label = f.querySelector('label'); const ctl = f.querySelector('input, select, textarea');
      if (!label || !ctl) return;
      if (!ctl.id) ctl.id = (ctl.name || 'field') + '-' + (++labelSeq);
      if (!label.htmlFor) label.htmlFor = ctl.id;
      const hint = label.querySelector('.hint');
      if (hint && hint.title && !ctl.getAttribute('aria-describedby')) {
        const hid = ctl.id + '-hint'; hint.id = hid; hint.setAttribute('role', 'note'); hint.setAttribute('aria-label', hint.title); ctl.setAttribute('aria-describedby', hid);
      }
    });
  }

  async function run(cfg) {
    const form = document.getElementById(cfg.form);
    const err = document.getElementById('form-error');
    err.textContent = '';
    const body = cfg.body ? cfg.body(serialise(form), form) : serialise(form);
    form.setAttribute('aria-busy', 'true');
    try {
      const r = await fetch(cfg.endpoint, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), credentials: 'omit', cache: 'no-store' });
      const json = await r.json();
      if (!r.ok) { const msg = typeof json.detail === 'string' ? json.detail : (json.detail || []).map(d => `${d.field || d.loc?.slice(-1)[0] || ''}: ${d.message || d.msg}`).join('; '); err.textContent = msg; markStale(msg); return; }
      clearStale();
      window._lastCalc = { calculator: json.calculator, inputs: body, downloadName: cfg.downloadName };
      if (cfg._user && !cfg._tracked && window.track) { cfg._tracked = true; window.track('calc_run', { calculator: json.calculator || '' }); }
      (cfg.render || render)(json, cfg);
    } catch (e) { err.textContent = tr('Could not reach the calculation service. Nothing was saved.'); markStale(tr('Could not reach the calculation service. Nothing was saved.')); }
    finally { form.removeAttribute('aria-busy'); }
  }

  window.initCalc = function (cfg) {
    const form = document.getElementById(cfg.form);
    associateLabels(form);
    prefillFromURL(form, cfg);
    if (cfg.sync) cfg.sync(form);
    if (window.openChangedSections) window.openChangedSections(form);
    form.addEventListener('submit', (e) => { e.preventDefault(); cfg._explicit = true; cfg._user = true; run(cfg); });
    let t; form.addEventListener('input', (e) => { if (e.isTrusted || e.detail === 'preset') cfg._user = true; clearTimeout(t); t = setTimeout(() => run(cfg), 350); });
    document.getElementById('btn-copy')?.addEventListener('click', (e) => { navigator.clipboard.writeText(document.getElementById('results').dataset.json || ''); e.target.textContent = tr('Copied'); setTimeout(() => e.target.textContent = tr('Copy JSON'), 1500); });
    document.getElementById('btn-print')?.addEventListener('click', () => window.print());
    document.getElementById('btn-link')?.addEventListener('click', (e) => {
      const url = deepLink(form, cfg); try { navigator.clipboard.writeText(url).catch(() => {}); } catch (err) {} history.replaceState(null, '', url); if (window.track) window.track('link_copied');
      e.target.textContent = tr('Link copied'); setTimeout(() => e.target.textContent = tr('Copy link'), 1500);
    });
    document.getElementById('btn-download')?.addEventListener('click', () => {
      const blob = new Blob([document.getElementById('results').dataset.json || '{}'], { type: 'application/json' });
      const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = (cfg.downloadName || 'oblique-result') + '.json'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    });
    if (cfg.autorun !== false) run(cfg);
  };
  window.fmtMoney = fmt; window.fmtPct = pct; window.escHtml = esc; window.renderResult = render; window.associateLabels = associateLabels;
  document.addEventListener('DOMContentLoaded', () => document.querySelectorAll('form').forEach(f => associateLabels(f)));
})();

/* ---- Remember where the visitor came from (utm_source), for enquiry attribution only ---- */
(function () { try { const u = new URLSearchParams(location.search).get('utm_source'); if (u) sessionStorage.setItem('utm_source', u.slice(0, 80)); } catch (e) {} })();
/* A visitor sent by an AI assistant whose link carries no utm_source: keep the assistant's name only, never the address they came from. */
window.aiSource = function (referrer) {
  let h = ''; try { h = new URL(referrer).hostname.toLowerCase(); } catch (e) { return ''; }
  const map = [['chatgpt.com', 'ai-chatgpt'], ['chat.openai.com', 'ai-chatgpt'], ['perplexity.ai', 'ai-perplexity'], ['copilot.microsoft.com', 'ai-copilot'],
    ['gemini.google.com', 'ai-gemini'], ['claude.ai', 'ai-claude'], ['meta.ai', 'ai-meta'], ['grok.com', 'ai-grok'], ['chat.deepseek.com', 'ai-deepseek'],
    ['chat.mistral.ai', 'ai-mistral'], ['you.com', 'ai-you'], ['phind.com', 'ai-phind']];
  const hit = map.find(([d]) => h === d || h.endsWith('.' + d));
  return hit ? hit[1] : '';
};
(function () { try { if (!sessionStorage.getItem('utm_source')) { const a = window.aiSource(document.referrer); if (a) sessionStorage.setItem('utm_source', a); } } catch (e) {} })();

/* ---- Working paper (PDF) + consent-led enquiry ------------------------------ */
(function () {
  const esc = window.escHtml;
  let config = null, pending = null, lastFocus = null;
  const $ = (id) => document.getElementById(id);

  async function loadConfig() {
    if (config) return config;
    try { config = await (await fetch('/api/v1/leads/config', { cache: 'no-store' })).json(); }
    catch (e) { config = { enabled: false }; }
    return config;
  }
  // Direct booking with context: Calendly stores UTM parameters with the event, so the adviser sees which calculator and service led here.
  function bookingLink(ctx) {
    const base = document.body.dataset.booking || document.body.dataset.contact || '/';
    const q = new URLSearchParams({ utm_source: sessionStorage.getItem('utm_source') || 'tax-tools', utm_medium: (ctx && ctx.calculator) || 'site', utm_campaign: (ctx && ctx.service) || 'free-call' });
    return base + (base.includes('?') ? '&' : '?') + q.toString();
  }
  window.bookingLink = bookingLink;
  // Cloudflare Turnstile (only when the site key is configured). Explicit render so it never loads where there is no form.
  const tsWidgets = {};
  window.mountTurnstile = function (slotId) {
    const key = document.body.dataset.turnstile; const slot = $(slotId); if (!key || !slot) return;
    const go = () => { if (!window.turnstile) { setTimeout(go, 200); return; } if (tsWidgets[slotId] !== undefined) { window.turnstile.reset(tsWidgets[slotId]); return; }
      tsWidgets[slotId] = window.turnstile.render(slot, { sitekey: key, theme: document.documentElement.getAttribute('data-theme') === 'light' ? 'light' : 'dark', size: 'flexible' }); };
    go();
  };
  window.turnstileToken = function (slotId) { return (window.turnstile && tsWidgets[slotId] !== undefined) ? (window.turnstile.getResponse(tsWidgets[slotId]) || '') : ''; };
  function download(blob, name) {
    const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name + '.pdf'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }
  async function fetchPdf(ctx, token) {
    const r = await fetch('/api/v1/pdf', { method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'omit',
      body: JSON.stringify({ calculator: ctx.calculator, inputs: ctx.inputs, page_url: location.href, token: token || null, lang: document.documentElement.lang === 'ar' ? 'ar' : 'en' }) });
    if (!r.ok) { let d = ''; try { d = (await r.json()).detail; } catch (e) {} throw new Error(typeof d === 'string' ? d : 'The working paper could not be generated.'); }
    download(await r.blob(), (ctx.downloadName || ('oblique-working-paper-' + ctx.calculator)).replace(/_/g, '-') + (document.documentElement.lang === 'ar' ? '-ar' : ''));
  }
  function openModal() {
    const m = $('lead-modal'); if (!m) return;
    lastFocus = document.activeElement; m.hidden = false; document.body.style.overflow = 'hidden'; if (window.track) window.track(pending.interest === 'expert_review' ? 'enquiry_opened' : 'pdf_requested', { detail: pending.service || '' });
    $('consent-contact-text').textContent = tr(config.consent_text.contact);
    $('consent-marketing-text').textContent = tr(config.consent_text.marketing);
    $('lead-privacy').textContent = `${config.controller}. ${config.retention} Your inputs go with the enquiry so the adviser has context. Details on the privacy page.`;
    $('lead-error').textContent = ''; $('lead-success').hidden = true; $('lead-form').hidden = false;
    const personalDefault = ['move_to_uae', 'personal_income_tax'].includes(pending.calculator) || (pending.calculator === 'tax_exposure_diagnostic' && (pending.inputs || {}).profile === 'personal');
    const radio = document.querySelector(`#lead-form input[name=profile][value=${personalDefault ? 'personal' : 'business'}]`); if (radio) { radio.checked = true; radio.dispatchEvent(new Event('change', { bubbles: true })); }
    $('lead-title').textContent = pending.serviceTitle ? pending.serviceTitle : tr(pending.interest === 'expert_review' ? 'Talk to Oblique about this' : 'Your working paper, as a PDF');
    const share = $('lead-form').querySelector('input[name=share_inputs]'); const hasInputs = pending.inputs && Object.keys(pending.inputs).length > 0;
    $('share-inputs-row').hidden = !hasInputs;
    if (pending.interest === 'expert_review') { share.checked = false; share.disabled = false; $('share-inputs-note').textContent = tr('(optional)'); }
    else { share.checked = true; share.disabled = true; $('share-inputs-note').textContent = tr('(needed to build the PDF)'); }
    if (pending.audience) { const r2 = document.querySelector(`#lead-form input[name=profile][value=${pending.audience}]`); if (r2) { r2.checked = true; r2.dispatchEvent(new Event('change', { bubbles: true })); } }
    $('lead-submit').textContent = tr(pending.interest === 'expert_review' ? 'Send' : 'Send my working paper');
    $('lead-desc').hidden = !!pending.serviceTitle;
    window.mountTurnstile('lead-turnstile');
    setTimeout(() => $('lead-name').focus(), 50);
  }
  function closeModal() {
    const m = $('lead-modal'); if (!m || m.hidden) return;
    m.hidden = true; document.body.style.overflow = ''; if (lastFocus) lastFocus.focus();
  }
  window.requestWorkingPaper = async function (ctx) {
    pending = ctx;
    const c = await loadConfig();
    if (!c.enabled) {  // no destination configured: PDFs are simply free; service enquiries go to the contact page
      if (ctx.interest === 'expert_review' || !ctx.inputs || !Object.keys(ctx.inputs).length) { if (window.track) window.track('call_clicked', { detail: ctx.service || '' }, true); location.href = bookingLink(ctx); return; }
      if (window.track) window.track('pdf_requested');
      try { await fetchPdf(ctx, null); } catch (e) { alert(e.message); }
      return;
    }
    openModal();
  };
  document.addEventListener('DOMContentLoaded', () => {
    const form = $('lead-form'); if (!form) return;
    $('lead-close').addEventListener('click', closeModal); $('lead-cancel').addEventListener('click', closeModal);
    form.querySelectorAll('input[name=profile]').forEach(r => r.addEventListener('change', () => { const personal = form.profile.value === 'personal'; $('lead-company-field').hidden = personal; $('lead-desc-business').hidden = personal; $('lead-desc-personal').hidden = !personal; }));
    $('lead-modal').addEventListener('click', (e) => { if (e.target === $('lead-modal')) closeModal(); });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeModal(); });
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      if (!form.reportValidity()) return;
      const err = $('lead-error'); err.textContent = '';
      const btn = $('lead-submit'); const label = btn.textContent; btn.disabled = true; btn.textContent = 'Preparing your working paper…'; form.setAttribute('aria-busy', 'true');
      const f = new FormData(form);
      const body = { name: f.get('name'), email: f.get('email'), phone: f.get('phone') || '', company: f.get('company') || '', message: f.get('message') || '',
        interest: pending.interest || ({ move_to_uae: 'relocation', tax_exposure_diagnostic: 'diagnostic' }[pending.calculator] || 'working_paper'),
        profile: f.get('profile') || 'business',
        consent_contact: !!f.get('consent_contact'), consent_marketing: !!f.get('consent_marketing'), consent_version: config.consent_version,
        service: pending.service || '',
        context: { calculator: pending.calculator, inputs: (f.get('share_inputs') || pending.interest !== 'expert_review') ? pending.inputs : {}, shared_inputs: !!(f.get('share_inputs') || pending.interest !== 'expert_review'), page_url: location.href.split('#')[0], source: (sessionStorage.getItem('utm_source') || ''), lang: document.documentElement.lang === 'ar' ? 'ar' : 'en' }, website: f.get('website') || '', turnstile_token: window.turnstileToken('lead-turnstile') };
      try {
        const r = await fetch('/api/v1/leads', { method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'omit', body: JSON.stringify(body) });
        const j = await r.json();
        if (!r.ok) { err.textContent = typeof j.detail === 'string' ? j.detail : (j.detail || []).map(d => `${d.field}: ${d.message}`).join('; '); return; }
        if (j.pdf_token) await fetchPdf(pending, j.pdf_token);
        form.hidden = true; const ok = $('lead-success'); ok.hidden = false; if (window.track) window.track('enquiry_sent', { detail: pending.service || '' });
        ok.innerHTML = `${tr(j.emailed ? 'Thank you. A copy is on its way to your inbox.' : 'Thank you. We will be in touch by email.')}${j.pdf_token ? ' ' + tr('Your PDF is downloading.') : ''}<br><a href="${esc(j.booking_url || '#')}" target="_blank" rel="noopener">${tr('Prefer to pick a time now? Book a free 30-minute call →')}</a>`;
        setTimeout(closeModal, 9000);
      } catch (ex) { err.textContent = ex.message || 'Something went wrong. Nothing was saved.'; }
      finally { btn.disabled = false; btn.textContent = label; form.removeAttribute('aria-busy'); }
    });
  });
  // Wire every #btn-pdf to the last calculation on the page (set by initCalc) if present.
  document.addEventListener('DOMContentLoaded', () => {
    const b = $('btn-pdf'); if (!b || b.dataset.wired) return;
    b.dataset.wired = '1';
    b.addEventListener('click', () => { if (window._lastCalc) window.requestWorkingPaper(window._lastCalc); });
  });
})();

/* ---- "Get precise figures" CTAs open the enquiry dialog when a destination is configured ---- */
(function () {
  document.addEventListener('DOMContentLoaded', async () => {
    const ctas = [...document.querySelectorAll('.results .cta-row a.btn-primary')];
    if (!ctas.length) return;
    let cfg; try { cfg = await (await fetch('/api/v1/leads/config', { cache: 'no-store' })).json(); } catch (e) { return; }
    if (!cfg.enabled) return;
    ctas.forEach(a => a.addEventListener('click', (e) => {
      if (!window._lastCalc) return;           // nothing calculated yet: fall through to the booking link
      e.preventDefault();
      window.requestWorkingPaper(Object.assign({}, window._lastCalc, { interest: 'expert_review' }));
    }));
    document.querySelectorAll('form .field').forEach(() => {});
  });
})();

/* ---- Game leaderboard embed: only where play.obliqueconsult.com allows framing ---- */
document.addEventListener('DOMContentLoaded', () => {
  const slot = document.getElementById('leaderboard-slot'); if (!slot) return;
  if (/(^|\.)obliqueconsult\.com$/.test(location.hostname)) {
    const f = document.createElement('iframe'); f.src = slot.dataset.src + (document.documentElement.getAttribute('data-theme') === 'light' ? '?theme=light' : ''); f.title = tr('Monthly leaderboard'); f.loading = 'lazy'; f.width = '320'; f.height = '340'; f.style.border = '0'; f.style.background = 'transparent';
    slot.appendChild(f);
  } else {
    slot.innerHTML = `<a class="card" href="${slot.dataset.src.replace('/embed/leaderboard', '/?utm_source=tax-tools')}"><h3 style="margin:0">${tr('Monthly leaderboard')}</h3><p class="muted" style="margin:6px 0 0">${tr('Shown here once the tools run on tax.obliqueconsult.com. Open the game →')}</p></a>`;
  }
});

/* ---- Next steps (specific services) and the confidence panel ---------------- */
(function () {
  const esc = window.escHtml;
  window.renderNextSteps = function (steps, ctx) {
    const box = document.getElementById('next-steps'); if (!box) return;
    if (!steps || !steps.length) { box.hidden = true; return; }
    box.hidden = false;
    box.innerHTML = `<h3>${tr('Next step')}</h3>` + steps.map(s =>
      `<div class="svc-row"><div><b>${esc(tr(s.title))}</b><span>${esc(tr(s.for))}</span></div>
       <button class="btn btn-ghost btn-sm" type="button" data-service="${esc(s.slug)}" data-title="${esc(tr(s.title))}" data-audience="${esc(s.audience)}">${tr('Free call →')}</button></div>`).join('') +
      `<p class="small muted" style="margin:8px 0 0">${tr("The calculation stays free. The review is the expert's judgement:")} <a href="/services">${tr('what each one includes')}</a>.</p>`;
  };
  window.renderConfidence = function (c) {
    const box = document.getElementById('confidence'); if (!box || !c) return;
    const labels = { verified: 'Verified', verified_secondary: 'Verified against practitioner sources', pending_verification: 'Pending verification', draft_law: 'Includes draft law' };
    const r = c.rules, t = c.calculation, f = c.fit;
    box.innerHTML = `
      <div><b>${tr('The rules')}</b><span class="${r.status === 'verified' ? 'ok' : 'warn'}">${esc(tr(labels[r.status] || r.status))}</span><br>${esc(tr(r.reviewed_by || ''))}${r.reviewed_on ? ' · ' + esc(r.reviewed_on) : ''}</div>
      <div><b>${tr('The calculation')}</b><span class="ok">${tr('Deterministic, tested')}</span><br>${tr('{} automated checks for this calculator, {} in total').replace('{}', t.checks).replace('{}', t.suite_total)}</div>
      <div><b>${tr('Your facts')}</b><span class="${f.confirmed ? 'ok' : 'warn'}">${tr(f.confirmed ? 'Confirmed to fit' : 'Not yet confirmed')}</span><br>${tr(f.confirmed ? 'Scope confirmed by you. Still an estimate, not advice.' : 'Answer the scope questions, or ask us.')}</div>`;
  };
  // Any button with data-service opens the enquiry dialog for that service.
  document.addEventListener('click', (e) => {
    const b = e.target.closest('[data-service]'); if (!b) return;
    const last = window._lastCalc || {}; if (window.track) window.track('service_clicked', { detail: b.dataset.service || '' });
    window.requestWorkingPaper({ calculator: last.calculator || 'tax_exposure_diagnostic', inputs: last.inputs || {}, interest: 'expert_review',
      service: b.dataset.service, serviceTitle: b.dataset.title, audience: b.dataset.audience, downloadName: last.downloadName });
  });
})();

/* ---- Light / dark toggle (preference kept in this browser only) ---- */
(function () {
  const root = document.documentElement;
  function apply(theme, persist) {
    root.setAttribute('data-theme', theme);
    const b = document.getElementById('theme-toggle');
    if (b) { b.textContent = theme === 'light' ? '☀' : '☾'; b.setAttribute('aria-label', theme === 'light' ? 'Switch to dark mode' : 'Switch to light mode'); }
    const f = document.querySelector('#leaderboard-slot iframe');
    if (f) { const base = f.src.split('?')[0]; f.src = theme === 'light' ? base + '?theme=light' : base; }
    if (persist) { try { localStorage.setItem('theme', theme); } catch (e) {} }
  }
  document.addEventListener('DOMContentLoaded', () => {
    apply(root.getAttribute('data-theme') || 'dark', false);
    document.getElementById('theme-toggle')?.addEventListener('click', () => apply(root.getAttribute('data-theme') === 'light' ? 'dark' : 'light', true));
    try { window.matchMedia('(prefers-color-scheme: light)').addEventListener('change', (e) => { if (!localStorage.getItem('theme')) apply(e.matches ? 'light' : 'dark', false); }); } catch (e) {}
  });
})();

/* ---- Reveal on scroll and hero bars (no-ops when reduced motion is preferred) ---- */
(function () {
  const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const els = document.querySelectorAll('.reveal');
  if (reduce || !('IntersectionObserver' in window)) { els.forEach(e => e.classList.add('in')); document.documentElement.classList.add('ready'); return; }
  const io = new IntersectionObserver(entries => entries.forEach(en => { if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); } }), { rootMargin: '0px 0px -8% 0px' });
  els.forEach(e => io.observe(e));
  requestAnimationFrame(() => requestAnimationFrame(() => document.documentElement.classList.add('ready')));
})();

/* ---- Information hints ----
   The "i" sits inside a <label>, so a tap would otherwise tick the checkbox or put the cursor in the input.
   Stop that, and focus the hint itself so its explanation shows. Tap anywhere else, or press Escape, to close it. */
document.addEventListener('click', (e) => {
  const h = e.target.closest && e.target.closest('.hint.info'); if (!h) return;
  e.preventDefault(); h.focus();
});
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && document.activeElement && document.activeElement.matches('.hint.info')) document.activeElement.blur(); });

/* ---- Mobile menu ---- */
(function () {
  document.addEventListener('DOMContentLoaded', () => {
    const btn = document.getElementById('nav-toggle'), menu = document.getElementById('mobile-menu'); if (!btn || !menu) return;
    const set = (open) => { menu.hidden = !open; btn.setAttribute('aria-expanded', open ? 'true' : 'false'); };
    btn.addEventListener('click', () => set(menu.hidden));
    menu.addEventListener('click', (e) => { if (e.target.closest('a')) set(false); });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !menu.hidden) { set(false); btn.focus(); } });
  });
})();

/* ---- Example chips, Refine sections, WhatsApp context, outbound click counts ---- */
(function () {
  const changed = (el) => el.type === 'checkbox' ? el.checked !== el.defaultChecked
    : el.tagName === 'SELECT' ? el.selectedIndex !== Math.max(0, [...el.options].findIndex(o => o.defaultSelected)) : el.value !== el.defaultValue;
  window.openChangedSections = function (form) {
    form.querySelectorAll('details').forEach(d => { if ([...d.querySelectorAll('input, select')].some(el => el.name && el.type !== 'hidden' && changed(el))) d.open = true; });
  };
  document.addEventListener('DOMContentLoaded', () => {
    // utm_source must be stored before the first event, so read it here too.
    try { const u = new URLSearchParams(location.search).get('utm_source'); if (u) sessionStorage.setItem('utm_source', u.slice(0, 80)); } catch (e) {}
    window.track('page_view');
    // #free-zone and similar anchors inside a collapsed section: open the way to them.
    if (location.hash && !location.hash.includes('=')) { try { const t = document.querySelector(location.hash); if (t) { let n = t; while (n) { if (n.tagName === 'DETAILS') n.open = true; n = n.parentElement; } t.scrollIntoView({ block: 'start' }); } } catch (e) {} }
    document.querySelectorAll('.presets').forEach(box => {
      const form = box.closest('form'); if (!form) return;
      box.addEventListener('click', (e) => {
        const b = e.target.closest('button[data-values]'); if (!b) return;
        let values = {}; try { values = JSON.parse(b.dataset.values); } catch (err) { return; }
        form.reset();
        for (const k in values) { const el = form.elements[k]; if (!el) continue; if (el.type === 'checkbox') el.checked = !!values[k]; else el.value = values[k]; el.dispatchEvent(new Event('change', { bubbles: true })); }
        form.querySelectorAll('details').forEach(d => { d.open = false; });
        window.openChangedSections(form);
        box.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b ? 'true' : 'false'));
        form.dispatchEvent(new CustomEvent('input', { bubbles: true, detail: 'preset' }));
        window.track('preset_used', { detail: b.dataset.preset || '' });
      });
    });
    // Deep link to an example: /uae/corporate-tax?example=freezone (used from articles on the main site).
    try { const ex = new URLSearchParams(location.search).get('example'); if (ex && !location.hash.includes('=')) { const chip = document.querySelector('.presets button[data-preset="' + ex.replace(/[^a-z0-9_-]/gi, '') + '"]'); if (chip) chip.click(); } } catch (e) {}
    document.querySelectorAll('details.refine').forEach(d => d.addEventListener('toggle', () => { if (d.open && !d.dataset.counted) { d.dataset.counted = '1'; window.track('refine_opened'); } }));
    // WhatsApp links carry the page title so the first message has context. No figures are included.
    const h1 = document.querySelector('main h1'); const num = document.body.dataset.whatsapp;
    if (num && h1) { const msg = 'Hello Oblique Consult. I am on "' + h1.innerText.trim() + '" on your tax tools site and would like to talk through my situation.';
      document.querySelectorAll('a.wa-link').forEach(a => { a.href = 'https://wa.me/' + num + '?text=' + encodeURIComponent(msg); }); }
    document.addEventListener('click', (e) => {
      const a = e.target.closest('a[href]'); if (!a) return; const h = a.getAttribute('href');
      const leaving = a.target !== '_blank';
      if (h.includes('wa.me/')) window.track('whatsapp_clicked', null, leaving);
      else if (h.includes('calendly.com')) window.track('call_clicked', null, leaving);
      else if (h.includes('play.obliqueconsult.com')) window.track('game_clicked', null, leaving);
    });
  });
})();

/* ---- Filing deadlines: date, days left, calendar file and Google Calendar link. Built in the browser; nothing is sent. ---- */
(function () {
  const esc = (s) => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const ymd = (iso, addDays) => { const d = new Date(iso + 'T00:00:00Z'); d.setUTCDate(d.getUTCDate() + (addDays || 0)); return d.toISOString().slice(0, 10).replace(/-/g, ''); };
  const pretty = (iso) => new Intl.DateTimeFormat(document.documentElement.lang === 'ar' ? 'ar-AE-u-ca-gregory-nu-latn' : 'en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' }).format(new Date(iso + 'T00:00:00Z'));
  const icsText = (s) => String(s).replace(/\\/g, '\\\\').replace(/;/g, '\;').replace(/,/g, '\\,').replace(/\r?\n/g, '\\n');
  const fold = (line) => { const out = []; let l = line; while (l.length > 73) { out.push(l.slice(0, 73)); l = ' ' + l.slice(73); } out.push(l); return out.join('\r\n'); };
  function details(d) {
    const booking = (document.body.dataset.booking || '') + '?utm_source=tax-tools&utm_medium=calendar-reminder';
    return [window.tr(d.rule), d.basis ? window.tr(d.basis) : '', window.tr('A desktop estimate of the date. Confirm it on the authority\'s portal.'),
      window.tr('Oblique Consult can prepare and file this for you. Book a free 30-minute call:') + ' ' + booking, location.origin + location.pathname].filter(Boolean).join('\n');
  }
  function ics(d, res) {
    const title = window.tr(d.title) + ' ' + window.tr('due'); const stamp = new Date().toISOString().replace(/[-:]/g, '').slice(0, 15) + 'Z';
    const alarm = (days) => ['BEGIN:VALARM', 'ACTION:DISPLAY', 'DESCRIPTION:' + icsText(title), 'TRIGGER:-P' + days + 'D', 'END:VALARM'];
    return ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Oblique Consult//Tax Intelligence//EN', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH', 'BEGIN:VEVENT',
      'UID:' + d.key + '-' + d.due_date + '-' + (res.calculator || 'tax') + '@tax.obliqueconsult.com', 'DTSTAMP:' + stamp, 'DTSTART;VALUE=DATE:' + ymd(d.due_date), 'DTEND;VALUE=DATE:' + ymd(d.due_date, 1),
      'SUMMARY:' + icsText(title), 'DESCRIPTION:' + icsText(details(d)), 'URL:' + location.origin + location.pathname, 'TRANSP:TRANSPARENT', ...alarm(30), ...alarm(7), 'END:VEVENT', 'END:VCALENDAR'].map(fold).join('\r\n') + '\r\n';
  }
  window.buildDeadlineICS = ics;
  window.renderDeadlines = function (list, res) {
    const box = document.getElementById('deadlines'); if (!box) return;
    if (!list.length) { box.hidden = true; box.innerHTML = ''; return; }
    const today = new Date(new Date().toISOString().slice(0, 10) + 'T00:00:00Z');
    box.hidden = false;
    box.innerHTML = list.map((d, i) => {
      if (!d.due_date) return `<div class="deadline"><div><span class="dl-label">${window.tr('Filing deadline')}</span><b>${esc(window.tr(d.title))}</b><p>${esc(window.tr(d.rule))} ${esc(window.tr(d.note || ''))}</p></div></div>`;
      const days = Math.round((new Date(d.due_date + 'T00:00:00Z') - today) / 86400000);
      const left = days < 0 ? `<span class="dl-days late">${window.tr('This date has passed')}</span>` : days === 0 ? `<span class="dl-days soon">${window.tr('Due today')}</span>`
        : `<span class="dl-days ${days <= 30 ? 'soon' : ''}">${window.tr('{} days left').replace('{}', days)}</span>`;
      const g = 'https://calendar.google.com/calendar/render?action=TEMPLATE&text=' + encodeURIComponent(window.tr(d.title) + ' ' + window.tr('due')) + '&dates=' + ymd(d.due_date) + '/' + ymd(d.due_date, 1) + '&details=' + encodeURIComponent(details(d));
      return `<div class="deadline${days < 0 ? ' late' : ''}"><div><span class="dl-label">${window.tr('Filing deadline')}</span><b>${esc(window.tr(d.title))}</b>
        <span class="dl-date">${esc(pretty(d.due_date))}</span> ${left}<p>${esc(window.tr(d.rule))} <span title="${esc(window.tr(d.note || ''))}" class="hint">?</span></p></div>
        <div class="dl-actions">${days < 0
          ? `<a class="btn btn-dark btn-sm" href="${esc((document.body.dataset.booking || '#') + '?utm_source=tax-tools&utm_medium=late-filing')}" target="_blank" rel="noopener">${window.tr('Talk to us about a late filing')}</a>`
          : `<button class="btn btn-ghost btn-sm" type="button" data-ics="${i}">${window.tr('Add to calendar')}</button><a class="btn btn-ghost btn-sm" href="${g}" target="_blank" rel="noopener" data-gcal="1">Google Calendar</a>`}</div></div>`;
    }).join('');
    box.querySelectorAll('button[data-ics]').forEach(b => b.addEventListener('click', () => {
      const d = list[Number(b.dataset.ics)]; const blob = new Blob([ics(d, res)], { type: 'text/calendar;charset=utf-8' });
      const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'oblique-' + d.key.replace(/_/g, '-') + '-' + d.due_date + '.ics'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
      if (window.track) window.track('reminder_added', { detail: d.key });
    }));
    box.querySelectorAll('a[data-gcal]').forEach(a => a.addEventListener('click', () => { if (window.track) window.track('reminder_added', { detail: 'google' }); }));
  };
})();
