"""Oblique Tax Intelligence web application.

Run locally:  uvicorn app.main:app --reload
API docs:     /api (page) and /openapi.json (schema)

Privacy and security posture (ported from the V4 review):
- No cookies, no storage, no analytics, no third-party scripts or fonts (fonts are self-hosted).
- Strict CSP and defensive headers on every response; API responses are no-store.
- JSON-only POSTs, 64 KB body cap, same-origin check on browser POSTs, unknown fields rejected.
- Validation errors never echo the submitted values.
- SITE_INDEXABLE=false (default) adds noindex until the rules carry expert sign-off.
"""
from __future__ import annotations

import os
import threading
from pathlib import Path

from fastapi import Response, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app import __version__
from app.api.routes import router as api_router
from app import fx as fx_feed
from app import events, i18n, journeys, services
from app.engine import diagnostic, gcc_compare, ksa_wht, personal_tax
from app.engine.core import load_rules

BASE = Path(__file__).resolve().parent
INDEXABLE = os.environ.get("SITE_INDEXABLE", "false").lower() in ("1", "true", "yes")
# Public origin used for canonical and social-preview URLs, e.g. https://tax.obliqueconsult.com (no trailing slash).
SITE_URL = os.environ.get("SITE_URL", "").rstrip("/")
import json as _json
import re as _re
# WhatsApp Business number in international format, digits only. Override with WHATSAPP_NUMBER; set it empty to hide the button.
WHATSAPP = _re.sub(r"\D", "", os.environ.get("WHATSAPP_NUMBER", "971506873135"))
try:
    TEAM = _json.loads((Path(__file__).resolve().parent / "team.json").read_text(encoding="utf-8"))
except Exception:  # noqa: BLE001
    TEAM = {}
if not (TEAM.get("reviewer") or {}).get("name"):
    TEAM["reviewer"] = {}
elif TEAM["reviewer"].get("photo") and not (Path(__file__).resolve().parent / "static" / "img" / "team" / TEAM["reviewer"]["photo"]).exists():
    TEAM["reviewer"]["photo"] = ""
if TEAM.get("reviewer"):
    TEAM["reviewer"]["initials"] = "".join(w[0] for w in TEAM["reviewer"]["name"].split()[:2]).upper()
ASSET_V = format(int(max(p.stat().st_mtime for p in (Path(__file__).resolve().parent / "static").rglob("*") if p.is_file())), "x")
MAX_BODY = 64 * 1024

app = FastAPI(
    title="Oblique Tax Intelligence API",
    version=__version__,
    description=("Deterministic GCC business-tax and relocation calculations with a full working-paper trace. "
                 "Desktop estimates only; not tax advice. Nothing is persisted."),
    contact={"name": "Oblique Consult", "url": "https://www.obliqueconsult.com/"},
    docs_url=None, redoc_url=None,   # the CDN-hosted viewers are blocked by our own CSP; /api and /openapi.json document the API
)
app.add_middleware(GZipMiddleware, minimum_size=800)
app.include_router(api_router)
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
templates = Jinja2Templates(directory=BASE / "templates")

TURNSTILE_SITE_KEY = os.environ.get("TURNSTILE_SITE_KEY", "") if (os.environ.get("TURNSTILE_SITE_KEY") and os.environ.get("TURNSTILE_SECRET")) else ""
_TS_SCRIPT = " https://challenges.cloudflare.com" if TURNSTILE_SITE_KEY else ""
CSP = (f"default-src 'self'; script-src 'self' 'unsafe-inline'{_TS_SCRIPT}; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
       f"font-src 'self'; connect-src 'self'; frame-src https://play.obliqueconsult.com{_TS_SCRIPT}; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
# 'unsafe-inline' is needed for the small per-page <script> blocks and Swagger UI; move them to files before production.


@app.middleware("http")
async def language_prefix(request: Request, call_next):
    """/ar/<path> serves the Arabic version of the pages that have one; anything else under /ar/ goes to English."""
    path = request.scope["path"]
    request.state.lang = "en"
    if path == "/ar" or path.startswith("/ar/"):
        inner = path[3:] or "/"
        if inner.rstrip("/") == "" or inner in i18n.AR_PATHS or inner.rstrip("/") in i18n.AR_PATHS:
            request.scope["path"] = inner if inner.startswith("/") else "/" + inner
            request.scope["raw_path"] = request.scope["path"].encode()
            request.state.lang = "ar"
        else:
            return RedirectResponse(url=inner + (("?" + request.scope["query_string"].decode()) if request.scope.get("query_string") else ""), status_code=302)
    return await call_next(request)


@app.middleware("http")
async def safety(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "0")
        if not length.isdigit() or int(length) > MAX_BODY:
            return JSONResponse({"detail": "Request too large."}, status_code=413)
        if not request.headers.get("content-type", "").startswith("application/json"):
            return JSONResponse({"detail": "JSON requests only."}, status_code=415)
        origin = request.headers.get("origin")
        if origin and origin.rstrip("/") != str(request.base_url).rstrip("/"):
            return JSONResponse({"detail": "Cross-origin requests are disabled."}, status_code=403)
    path = request.scope["path"]          # read before the language middleware strips /ar
    response = await call_next(request)
    # AI agents do not run the page script, so they are counted here: the agent's public name and the page, nothing else.
    if request.method == "GET" and response.status_code == 200 and not path.startswith(("/static/", "/api/")):
        agent = events.ai_agent(request.headers.get("user-agent", ""))
        row = events.record_agent_fetch(agent, path) if agent else None
        if row:
            threading.Thread(target=events.store, args=(row,), daemon=True).start()
    response.headers.update({
        "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=(), interest-cohort=()",
        "Content-Security-Policy": CSP,
    })
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    elif request.url.path.startswith("/static/"):
        # Assets are referenced with ?v=<build>, so they can be cached for a long time.
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if request.url.query.startswith("v=") else "public, max-age=3600"
    if request.headers.get("x-forwarded-proto", request.url.scheme) == "https":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if not INDEXABLE:
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    # Report which fields failed and why, but never echo the submitted values.
    detail = [{"field": ".".join(str(p) for p in e.get("loc", []) if p != "body"), "message": e.get("msg", "invalid")} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": detail})


# Links to the tax game (a separate site) stay hidden until it is live.
# Set GAME_LIVE=true once play.obliqueconsult.com opens the game.
GAME_LIVE = os.environ.get("GAME_LIVE", "").strip().lower() in ("1", "true", "yes")

SITE = {"name": "Oblique Tax Intelligence", "company": "Oblique Consult", "tagline": "Tax clarity. In seconds.",
        "company_url": "https://www.obliqueconsult.com/", "contact_url": "https://www.obliqueconsult.com/contact-us",
        "game_url": "https://play.obliqueconsult.com", "game_utm": "?utm_source=tax-tools", "game_live": GAME_LIVE,
        "booking_url": "https://calendly.com/alina-obliqueconsult/30min", "asset_v": ASSET_V,
        "whatsapp": WHATSAPP, "reviewer": TEAM.get("reviewer") or {}, "proof": TEAM.get("proof") or [], "turnstile_site_key": TURNSTILE_SITE_KEY,
        "version": __version__, "indexable": INDEXABLE,
        "rules_versions": {"AE": load_rules("ae")["ruleset_version"], "SA": load_rules("sa")["ruleset_version"],
                           "GCC": gcc_compare.profiles()["ruleset_version"], "Personal": personal_tax.rules()["ruleset_version"]}}

MODULES = [
    {"slug": "uae/corporate-tax", "title": "UAE Corporate Tax", "audience": "CFO, finance manager, business owner",
     "blurb": "From accounting profit to tax due. Reliefs, Free Zone status, losses, Pillar Two screen.", "priority": "P0", "jur": "AE"},
    {"slug": "vat?j=AE", "title": "UAE VAT", "audience": "Finance, tax, operations",
     "blurb": "Add it, strip it, or run a full return with reverse charge and partial exemption.", "priority": "P0", "jur": "AE"},
    {"slug": "ksa/zakat-income-tax", "title": "KSA Zakat & Income Tax", "audience": "CFO, tax director",
     "blurb": "The zakat base under the 2024 Regulations, split between zakat and 20% income tax by ownership.", "priority": "P0", "jur": "SA"},
    {"slug": "ksa/withholding-tax", "title": "KSA VAT & Withholding Tax", "audience": "Tax, procurement, treasury",
     "blurb": "Withholding on payments abroad, by category, with treaty rates and gross-up.", "priority": "P0", "jur": "SA"},
    {"slug": "gcc/compare", "title": "GCC Tax Comparison", "audience": "Regional CFO, MNC",
     "blurb": "One operation, six countries. Scope and Pillar Two shown separately, not blended.", "priority": "P0", "jur": "GCC"},
    {"slug": "move", "title": "Move to the UAE", "audience": "Founders, executives, expatriates",
     "blurb": "Your tax at home against the UAE. Eight countries to move from.", "priority": "P0", "jur": "Relocation"},
    {"slug": "diagnose", "title": "Tax Exposure Diagnostic", "audience": "Anyone unsure where to start",
     "blurb": "Ten questions. One ordered action list.", "priority": "P0", "jur": "GCC"},
    {"slug": "uae/corporate-tax#free-zone", "title": "UAE Free Zone Eligibility", "audience": "Tax director, business owner",
     "blurb": "The de minimis test, inside the Corporate Tax calculator.", "priority": "P1", "jur": "AE"},
]


# Calculator pages that carry WebApplication and breadcrumb data for search engines and AI agents (base.html).
TOOL_PATHS = {"/uae/corporate-tax", "/vat", "/ksa/zakat-income-tax", "/ksa/withholding-tax", "/gcc/compare", "/diagnose"}


def ctx(request: Request, **kw) -> dict:
    lang = getattr(request.state, "lang", "en")
    path = request.scope["path"]
    qs = request.scope.get("query_string", b"").decode()
    page_path = path + ("?" + qs if qs else "")
    origin = SITE_URL or f"{request.headers.get('x-forwarded-proto', request.url.scheme)}://{request.url.netloc}"
    # Canonical: language prefix + path; the only query string that makes a distinct page is the KSA VAT calculator.
    canon_q = "?j=SA" if (path == "/vat" and request.query_params.get("j", "").upper() == "SA") else ""
    canonical = origin + ("/ar" if lang == "ar" else "") + ("" if (path == "/" and lang == "ar") else path) + canon_q
    return {"request": request, "site": SITE, "modules": MODULES, "lang": lang, "dir": i18n.LANGS[lang]["dir"],
            "L": "/ar" if lang == "ar" else "", "t": (lambda s: i18n.t(s, lang)),
            "has_ar": path in i18n.AR_PATHS, "alt_url": (page_path if lang == "ar" else "/ar" + ("" if path == "/" else page_path)),
            "i18n_json": i18n.client_catalog(lang), "ar_paths": sorted(i18n.AR_PATHS), "canonical": canonical, "origin": origin,
            "tool_page": path in TOOL_PATHS or path.startswith("/personal-tax/"), **kw}


def page(request: Request, name: str, status_code: int = 200, **kw):
    return templates.TemplateResponse(request, name, ctx(request, **kw), status_code=status_code)


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    quick = gcc_compare.compare(gcc_compare.GCCScenario())
    return page(request, "home.html", quick=quick, profiles=gcc_compare.profiles(), origins=personal_tax.enabled_countries())


@app.get("/uae/corporate-tax", response_class=HTMLResponse)
def page_uae_ct(request: Request):
    return page(request, "uae_ct.html", rules=load_rules("ae"))


@app.get("/vat", response_class=HTMLResponse)
def page_vat(request: Request, j: str = "AE"):
    j = j.upper() if j.upper() in ("AE", "SA") else "AE"
    return page(request, "vat.html", jur=j, rules=load_rules(j))


@app.get("/ksa/zakat-income-tax", response_class=HTMLResponse)
def page_ksa_zakat(request: Request):
    return page(request, "ksa_zakat.html", rules=load_rules("sa"))


@app.get("/ksa/withholding-tax", response_class=HTMLResponse)
def page_ksa_wht(request: Request):
    return page(request, "ksa_wht.html", categories=ksa_wht.categories(), rules=load_rules("sa"))


@app.get("/gcc/compare", response_class=HTMLResponse)
def page_gcc(request: Request):
    return page(request, "gcc_compare.html", profiles=gcc_compare.profiles())


@app.get("/move", response_class=HTMLResponse)
def page_move(request: Request, origin: str | None = None):
    origins = personal_tax.enabled_countries()
    sel = origin.upper() if origin and origin.upper() in origins else "GB"
    return page(request, "move.html", origins=origins, selected=sel, fx=fx_feed.table(), personal=personal_tax.rules())


@app.get("/move/{origin}-to-uae", response_class=HTMLResponse)
def page_move_origin(request: Request, origin: str):
    origins = personal_tax.enabled_countries()
    code = {v["name"].lower().replace(" ", "-").replace("-sar", ""): c for c, v in origins.items()} | {c.lower(): c for c in origins} | {"uk": "GB", "usa": "US", "united-states": "US", "united-kingdom": "GB", "hong-kong": "HK"}
    sel = code.get(origin.lower())
    if not sel:
        return page(request, "404.html", status_code=404)
    return page(request, "move.html", origins=origins, selected=sel, fx=fx_feed.table(), personal=personal_tax.rules())


@app.get("/personal-tax", response_class=HTMLResponse)
def page_personal_index(request: Request):
    return page(request, "personal_index.html", origins=personal_tax.enabled_countries(), personal=personal_tax.rules())


@app.get("/personal-tax/{code}", response_class=HTMLResponse)
def page_personal(request: Request, code: str):
    origins = personal_tax.enabled_countries()
    code = code.upper()
    if code not in origins:
        return page(request, "404.html", status_code=404)
    return page(request, "personal_tax.html", code=code, c=origins[code], personal=personal_tax.rules())


@app.get("/diagnose", response_class=HTMLResponse)
def page_diagnose(request: Request, profile: str = "business"):
    profile = profile if profile in ("business", "gcc", "personal") else "business"
    return page(request, "diagnose.html", questions=diagnostic.question_list(), profile=profile)


PATHS = {
    "business": {"title": "Check my business tax", "lead": "UAE Corporate Tax, VAT, Saudi zakat. Start with the number, then see what is still open.",
                 "tools": [("UAE Corporate Tax", "/uae/corporate-tax", "From accounting profit to tax due, with reliefs and Free Zone status."), ("UAE VAT", "/vat?j=AE", "Add it, strip it, or run the return."),
                           ("KSA Zakat & Income Tax", "/ksa/zakat-income-tax", "The base, the split, the bill."), ("KSA VAT", "/vat?j=SA", "15%, returns and registration.")],
                 "diagnostic": "business", "journeys": ["free-zone-selling-to-mainland"], "services": ["uae_ct_review", "free_zone_review", "sbr_check", "vat_registration", "zakat_computation", "einvoicing_readiness"]},
    "gcc": {"title": "Expand or trade across the GCC", "lead": "One operation, several tax systems. Compare them, price a cross-border deal, find the exposure.",
            "tools": [("GCC comparison", "/gcc/compare", "Six countries side by side, scope and Pillar Two kept apart."), ("KSA Withholding Tax", "/ksa/withholding-tax", "What a Saudi customer will deduct, and when a treaty stops it."),
                      ("KSA VAT", "/vat?j=SA", "Reverse charge and registration."), ("UAE Corporate Tax", "/uae/corporate-tax", "Including the foreign tax credit.")],
            "diagnostic": "gcc", "journeys": ["uae-saudi-transactions"], "services": ["uae_ksa_transaction", "wht_treaty", "tp_documentation", "dmtt_assessment"]},
}


@app.get("/start/{path}", response_class=HTMLResponse)
def start_path(request: Request, path: str):
    if path == "move":
        return page_move(request)
    if path not in PATHS:
        return page(request, "404.html", status_code=404)
    p = PATHS[path]
    return page(request, "path.html", path=path, p=p, journeys=[journeys.get(s) for s in p["journeys"]], services=[services.get(s) for s in p["services"]])


@app.get("/journeys", response_class=HTMLResponse)
def journeys_index(request: Request):
    return page(request, "journeys.html", items=[journeys.get(s) for s in journeys.JOURNEYS])


@app.get("/journeys/{slug}", response_class=HTMLResponse)
def journey_page(request: Request, slug: str):
    if slug not in journeys.JOURNEYS:
        return page(request, "404.html", status_code=404)
    j = journeys.get(slug)
    return page(request, "journey.html", j=j, service=services.get(j["service"]))


@app.get("/services", response_class=HTMLResponse)
def services_index(request: Request):
    return page(request, "services.html", business=[services.get(s) for s, v in services.SERVICES.items() if v["audience"] == "business"],
                personal=[services.get(s) for s, v in services.SERVICES.items() if v["audience"] == "personal"])


@app.get("/guides", response_class=HTMLResponse)
def guides_index(request: Request):
    return page(request, "guides.html", profiles=gcc_compare.profiles(), origins=personal_tax.enabled_countries())


@app.get("/guides/{code}", response_class=HTMLResponse)
def guide(request: Request, code: str):
    data = gcc_compare.profiles()
    code = code.upper()
    if code not in data["jurisdictions"]:
        return page(request, "404.html", status_code=404)
    rules = load_rules(code) if code in ("AE", "SA") else None
    return page(request, "guide.html", code=code, p=data["jurisdictions"][code], profiles=data, rules=rules)


@app.get("/compare/{a}-vs-{b}", response_class=HTMLResponse)
def compare_pair(request: Request, a: str, b: str):
    data = gcc_compare.profiles()
    a, b = a.upper(), b.upper()
    if a not in data["jurisdictions"] or b not in data["jurisdictions"] or a == b:
        return page(request, "404.html", status_code=404)
    result = gcc_compare.compare(gcc_compare.GCCScenario(jurisdictions=[a, b]))
    return page(request, "compare_pair.html", a=a, b=b, pa=data["jurisdictions"][a], pb=data["jurisdictions"][b], result=result)


@app.get("/methodology", response_class=HTMLResponse)
def methodology(request: Request):
    return page(request, "methodology.html", ae=load_rules("ae"), sa=load_rules("sa"), gcc=gcc_compare.profiles(), personal=personal_tax.rules(), fx=fx_feed.table())


@app.get("/api", response_class=HTMLResponse)
def api_page(request: Request):
    return page(request, "api.html")


@app.get("/privacy", response_class=HTMLResponse)
def privacy(request: Request):
    return page(request, "privacy.html")


@app.get("/disclaimer", response_class=HTMLResponse)
def disclaimer(request: Request):
    return page(request, "disclaimer.html")


@app.get("/robots.txt", response_class=PlainTextResponse)
def robots():
    if INDEXABLE:
        return f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n"
    return "User-agent: *\nDisallow: /\n"


@app.get("/llms.txt", response_class=PlainTextResponse, include_in_schema=False)
def llms_txt(request: Request):
    """A plain page list for AI assistants (llmstxt.org). Opens with search engines: only when SITE_INDEXABLE is true."""
    if not INDEXABLE:
        return PlainTextResponse("Not Found\n", status_code=404)
    b = SITE_URL or str(request.base_url).rstrip("/")
    return f"""# Oblique Tax Intelligence

> Free UAE and Saudi tax calculators from Oblique Consult, a tax and accounting advisory firm in Dubai. Every result shows its working step by step, the rule and official source behind each step, and the questions still open. Results are desktop estimates from the figures entered. They are not tax advice.

Key facts:

- Publisher: Oblique Consult, {SITE["company_url"]}
- Languages: English, and Arabic under /ar/ for the main calculators
- Cost: free, no sign-up, inputs are not stored
- Rules: each rule carries a source, an effective date and a review status. See Methodology and What changed
- For software agents: the same engine is a JSON API. Start from the API description below. Do not work a result out from the page text

## Calculators

- [UAE Corporate Tax]({b}/uae/corporate-tax): From accounting profit to tax due: 0% and 9% bands, Small Business Relief, the Qualifying Free Zone Person test with the de minimis limit, losses, the interest cap and the filing deadline
- [UAE VAT]({b}/vat): Add or extract 5% VAT, prepare a period return with reverse charge and partial exemption, and check registration thresholds
- [Saudi zakat and income tax]({b}/ksa/zakat-income-tax): The zakat base under the 2024 Executive Regulations, with the mixed-ownership split between 2.5% zakat and 20% corporate income tax
- [Saudi withholding tax]({b}/ksa/withholding-tax): Withholding by payment category (5% to 20%), treaty rates and contractual gross-up
- [GCC comparison]({b}/gcc/compare): Corporate tax, zakat, withholding tax, VAT and minimum top-up tax across the six GCC states for the same operation
- [Move to the UAE]({b}/move): Home-country income tax and contributions against the UAE's 0% personal income tax
- [Personal income tax by country]({b}/personal-tax): Tax and contributions on a salary in the UK, US, India, Singapore, Hong Kong, Australia, Germany and South Africa
- [Tax exposure diagnostic]({b}/diagnose): Ten yes or no questions become an ordered action list for UAE and Saudi tax

## Guides

- [GCC tax guides]({b}/guides): One page per Gulf state: corporate tax, VAT, zakat, withholding and minimum top-up tax
- [Cross-border journeys]({b}/journeys): Three cross-border decisions worked through with live numbers
- [Services]({b}/services): What each Oblique Consult review includes and what it leaves out

## Method and trust

- [Methodology]({b}/methodology): Every rule behind the calculators with its source, effective date and review status, and what each calculator leaves out
- [What changed]({b}/changes): Every change to the rules, dated and sourced
- [Disclaimer]({b}/disclaimer): Estimates only, not tax advice
- [Privacy]({b}/privacy): No cookies, no tracking of people, inputs not stored

## API

- [API description (OpenAPI, JSON)]({b}/openapi.json): Every endpoint, input field and default
- [API guide]({b}/api): How to call the engine, with examples
- [Rules as data]({b}/api/v1/rules): The rule sets behind the calculators, with versions

## Optional

- [Site map]({b}/sitemap.xml)
- [Oblique Consult]({SITE["company_url"]}): The firm's main website, services and contact details
- [Book a call]({SITE["contact_url"]}): Speak to the tax team about your own numbers
"""


def _changes() -> list[dict]:
    out = []
    for key, label, data in [("AE", "UAE", load_rules("ae")), ("SA", "Saudi Arabia", load_rules("sa")),
                             ("GCC", "GCC comparison", gcc_compare.profiles()), ("Personal", "Personal tax", personal_tax.rules())]:
        for c in data.get("changelog", []):
            out.append({"topic": key, "label": label, **c})
    return sorted(out, key=lambda c: (c["date"], c["version"]), reverse=True)


@app.get("/changes", response_class=HTMLResponse)
def changes(request: Request):
    return page(request, "changes.html", entries=_changes())


@app.get("/sitemap.xml", response_class=Response, include_in_schema=False)
def sitemap(request: Request):
    base = SITE_URL or str(request.base_url).rstrip("/")
    codes = list(gcc_compare.profiles()["jurisdictions"])
    origins = personal_tax.enabled_countries()
    urls = ["/", "/uae/corporate-tax", "/vat", "/ksa/zakat-income-tax", "/ksa/withholding-tax", "/gcc/compare", "/move", "/diagnose",
            "/personal-tax", "/guides", "/methodology", "/api", "/privacy", "/disclaimer", "/changes", "/start/business", "/start/gcc", "/journeys", "/services"]
    urls += [f"/journeys/{s}" for s in journeys.JOURNEYS]
    urls += [f"/guides/{c}" for c in codes]
    urls += [f"/compare/{a}-vs-{b}" for i, a in enumerate(codes) for b in codes[i + 1:]]
    urls += [f"/move/{c.lower()}-to-uae" for c in origins] + [f"/personal-tax/{c}" for c in origins]
    def entry(u: str) -> str:
        if u in i18n.AR_PATHS:
            ar = f"{base}/ar{'' if u == '/' else u}"
            return (f'<url><loc>{base}{u}</loc><xhtml:link rel="alternate" hreflang="en" href="{base}{u}"/><xhtml:link rel="alternate" hreflang="ar" href="{ar}"/></url>'
                    f'<url><loc>{ar}</loc><xhtml:link rel="alternate" hreflang="en" href="{base}{u}"/><xhtml:link rel="alternate" hreflang="ar" href="{ar}"/></url>')
        return f"<url><loc>{base}{u}</loc></url>"
    body = "".join(entry(u) for u in urls)
    return Response(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">{body}</urlset>', media_type="application/xml")
