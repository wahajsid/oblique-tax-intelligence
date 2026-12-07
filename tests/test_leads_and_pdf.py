"""Lead capture (consent, sinks, rate limit, honeypot) and PDF working papers."""
import json
import sqlite3
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app import leads, pdf
from app.main import app

client = TestClient(app)

LEAD = {"name": "Test Person", "email": "test@example.com", "company": "Example LLC", "consent_contact": True, "consent_marketing": False,
        "consent_version": leads.CONSENT_VERSION, "context": {"calculator": "uae_corporate_tax", "inputs": {"accounting_profit": 1500000, "revenue": 12000000}, "page_url": "https://x.test/uae/corporate-tax"}}


@pytest.fixture
def sqlite_sink(tmp_path, monkeypatch):
    path = tmp_path / "leads.sqlite"
    for var in ("RESEND_API_KEY", "LEAD_EMAIL_TO", "LEAD_WEBHOOK_URL", "HUBSPOT_PORTAL_ID", "HUBSPOT_FORM_GUID"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("LEADS_SQLITE_PATH", str(path))
    leads._hits.clear()
    return path


@pytest.fixture
def m365_sink(monkeypatch):
    for var in ("RESEND_API_KEY", "LEAD_WEBHOOK_URL", "HUBSPOT_PORTAL_ID", "HUBSPOT_FORM_GUID", "LEADS_SQLITE_PATH"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("MS_TENANT_ID", "tenant-id"); monkeypatch.setenv("MS_CLIENT_ID", "client-id"); monkeypatch.setenv("MS_CLIENT_SECRET", "secret")
    monkeypatch.setenv("MS_SENDER", "tax@obliqueconsult.com"); monkeypatch.setenv("LEAD_EMAIL_TO", "info@obliqueconsult.com, wahaj@obliqueconsult.com")
    calls = []

    class FakeResp:
        def __init__(self, payload): self._p = payload
        def raise_for_status(self): return None
        def json(self): return self._p

    def fake_post(url, **kw):
        calls.append((url, kw))
        return FakeResp({"access_token": "tok"} if "oauth2" in url else {})
    monkeypatch.setattr(leads.httpx, "post", fake_post)
    leads._hits.clear()
    return calls


@pytest.fixture
def no_sink(monkeypatch):
    for var in ("RESEND_API_KEY", "LEAD_EMAIL_TO", "LEAD_WEBHOOK_URL", "HUBSPOT_PORTAL_ID", "HUBSPOT_FORM_GUID", "LEADS_SQLITE_PATH"):
        monkeypatch.delenv(var, raising=False)
    leads._hits.clear()


# ---------------------------------------------------------------- PDF --------
@pytest.mark.parametrize("calculator,inputs", [
    ("uae_corporate_tax", {"accounting_profit": 1500000, "revenue": 12000000}),
    ("vat", {"jurisdiction": "AE", "amount": 1000}),
    ("ksa_zakat_income_tax", {"share_capital": 4000000, "book_net_profit": 1000000}),
    ("ksa_withholding_tax", {"payments": [{"category": "royalties", "amount": 100000}]}),
    ("personal_income_tax", {"country": "GB", "gross_income": 75000}),
    ("move_to_uae", {"origin": "US", "gross_income": 200000}),
    ("gcc_compare", {"taxable_profit": 1000000}),
    ("tax_exposure_diagnostic", {"profile": "personal", "answers": {"deadline": "yes", "cross_border": "no", "residency": "unknown", "eligibility": "no", "records": "no"}}),
])
def test_pdf_renders_for_every_calculator(calculator, inputs):
    data, res = pdf.render_pdf(calculator, inputs, prepared_for="QA")
    assert data[:5] == b"%PDF-" and len(data) > 3000
    assert res  # recomputed, not echoed


def test_pdf_recomputes_and_ignores_client_figures():
    # Inputs decide the figures; nothing in the request can set an output value.
    data, res = pdf.render_pdf("uae_corporate_tax", {"accounting_profit": 1000000, "revenue": 10000000, "scope_confirmed": True, "special_regime": "no"})
    assert res["outputs"]["corporate_tax_payable"] == 56250.0
    with pytest.raises(Exception):
        pdf.render_pdf("uae_corporate_tax", {"accounting_profit": 1, "corporate_tax_payable": 0})  # extra='forbid'


def test_pdf_endpoint_free_when_no_sink(no_sink):
    r = client.post("/api/v1/pdf", json={"calculator": "vat", "inputs": {"amount": 100}})
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf" and r.content[:5] == b"%PDF-"
    assert "attachment" in r.headers["content-disposition"]
    assert client.post("/api/v1/pdf", json={"calculator": "nope", "inputs": {}}).status_code == 422
    assert client.post("/api/v1/pdf", json={"calculator": "vat", "inputs": {"amount": "x"}}).status_code == 422


# -------------------------------------------------------------- leads --------
def test_leads_disabled_without_sink(no_sink):
    assert client.get("/api/v1/leads/config").json()["enabled"] is False
    assert client.post("/api/v1/leads", json=LEAD).status_code == 503


def test_lead_flow_with_sqlite_sink(sqlite_sink):
    cfg = client.get("/api/v1/leads/config").json()
    assert cfg["enabled"] is True and cfg["consent_version"] == leads.CONSENT_VERSION and "contact" in cfg["consent_text"]
    # PDF now gated
    assert client.post("/api/v1/pdf", json={"calculator": "vat", "inputs": {"amount": 100}}).status_code == 403
    r = client.post("/api/v1/leads", json=LEAD)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["status"] == "received" and j["delivery"] == {"sqlite": "ok"} and j["pdf_token"]
    # token unlocks the PDF
    r2 = client.post("/api/v1/pdf", json={"calculator": "uae_corporate_tax", "inputs": LEAD["context"]["inputs"], "token": j["pdf_token"]})
    assert r2.status_code == 200 and r2.content[:5] == b"%PDF-"
    assert client.post("/api/v1/pdf", json={"calculator": "vat", "inputs": {"amount": 1}, "token": "bad:1:2"}).status_code == 403
    # stored record carries consent text, version and timestamp, hashed IP only
    con = sqlite3.connect(sqlite_sink)
    rows = con.execute("SELECT record FROM leads").fetchall(); con.close()
    assert len(rows) == 1
    rec = json.loads(rows[0][0])
    assert rec["consents"]["contact"] == {"given": True, "version": leads.CONSENT_VERSION, "text": leads.CONSENT_TEXT["contact"], "at": rec["consents"]["contact"]["at"]}
    assert rec["consents"]["marketing"]["given"] is False and rec["consents"]["marketing"]["at"] is None
    assert "ip_hash" in rec and "ip" not in rec and rec["context"]["calculator"] == "uae_corporate_tax"


def test_lead_requires_contact_consent_and_valid_email(sqlite_sink):
    bad = dict(LEAD, consent_contact=False)
    assert client.post("/api/v1/leads", json=bad).status_code == 422
    bad = dict(LEAD, email="not-an-email")
    assert client.post("/api/v1/leads", json=bad).status_code == 422
    r = client.post("/api/v1/leads", json=dict(LEAD, extra_field=1))
    assert r.status_code == 422


def test_lead_honeypot_and_rate_limit(sqlite_sink, monkeypatch):
    hp = client.post("/api/v1/leads", json=dict(LEAD, website="http://spam"))
    assert hp.status_code == 200 and hp.json()["pdf_token"] is None  # silently dropped
    con = sqlite3.connect(sqlite_sink)
    assert con.execute("SELECT COUNT(*) FROM sqlite_master WHERE name='leads'").fetchone()[0] == 0  # nothing was ever stored
    con.close()
    monkeypatch.setenv("LEAD_RATE_LIMIT_PER_HOUR", "2")
    leads._hits.clear()
    assert client.post("/api/v1/leads", json=LEAD).status_code == 200
    assert client.post("/api/v1/leads", json=LEAD).status_code == 200
    assert client.post("/api/v1/leads", json=LEAD).status_code == 429


def test_lead_delivery_failure_reported(sqlite_sink, monkeypatch):
    monkeypatch.setenv("LEADS_SQLITE_PATH", "/nonexistent-dir/leads.sqlite")
    assert client.post("/api/v1/leads", json=LEAD).status_code == 502


def test_pdf_token_expiry():
    t = leads.pdf_token("abc", ttl_seconds=-1)
    assert leads.verify_pdf_token(t) is False
    assert leads.verify_pdf_token(leads.pdf_token("abc")) is True


def test_old_enquiries_endpoint_gone():
    assert client.post("/api/v1/enquiries", json={}).status_code == 410


def test_pages_include_dialog_and_pdf_button(no_sink):
    html = client.get("/uae/corporate-tax").text
    assert 'id="lead-modal"' in html and 'id="btn-pdf"' in html and 'name="consent_marketing"' in html


def test_lead_profile_recorded(sqlite_sink):
    r = client.post("/api/v1/leads", json=dict(LEAD, profile="personal", interest="relocation", company=""))
    assert r.status_code == 200
    con = sqlite3.connect(sqlite_sink)
    rec = json.loads(con.execute("SELECT record FROM leads ORDER BY received_at DESC").fetchone()[0]); con.close()
    assert rec["profile"] == "personal" and rec["interest"] == "relocation"


def test_m365_sink_sends_via_graph_with_pdf(m365_sink):
    assert client.get("/api/v1/leads/config").json()["processors"] == ["m365"]
    r = client.post("/api/v1/leads", json=LEAD)
    assert r.status_code == 200 and r.json()["delivery"] == {"m365": "ok", "visitor_email": "ok"}
    token_call, send_call, token_call_2, ack_call = m365_sink      # internal notification, then the visitor's acknowledgement
    ack = ack_call[1]["json"]["message"]
    assert [x["emailAddress"]["address"] for x in ack["toRecipients"]] == ["test@example.com"]          # goes to the visitor only
    assert ack["replyTo"][0]["emailAddress"]["address"] == "info@obliqueconsult.com"                     # replies reach the team
    assert ack["attachments"][0]["name"] == "oblique-working-paper-uae-corporate-tax.pdf"
    assert ack["subject"] == "Your working paper: UAE Corporate Tax" and "one working day" in ack["body"]["content"]
    assert token_call[0] == "https://login.microsoftonline.com/tenant-id/oauth2/v2.0/token"
    assert token_call[1]["data"]["grant_type"] == "client_credentials"
    assert send_call[0] == "https://graph.microsoft.com/v1.0/users/tax@obliqueconsult.com/sendMail"
    assert send_call[1]["headers"]["Authorization"] == "Bearer tok"
    msg = send_call[1]["json"]["message"]
    assert [x["emailAddress"]["address"] for x in msg["toRecipients"]] == ["info@obliqueconsult.com", "wahaj@obliqueconsult.com"]
    assert msg["replyTo"][0]["emailAddress"]["address"] == "test@example.com"
    assert msg["attachments"][0]["name"] == "oblique-working-paper-uae-corporate-tax.pdf" and msg["attachments"][0]["contentType"] == "application/pdf"
    assert "SECRET" not in str(send_call[1]) and "secret" not in send_call[1]["headers"]["Authorization"]


def test_lead_without_shared_inputs_gets_no_pdf_but_is_recorded(sqlite_sink):
    body = dict(LEAD, interest="expert_review", service="free_zone_review", message="Is my mainland revenue a problem?",
                context={"calculator": "uae_corporate_tax", "inputs": {}, "shared_inputs": False, "page_url": "https://x.test/uae/corporate-tax", "source": "website"})
    r = client.post("/api/v1/leads", json=body)
    assert r.status_code == 200
    j = r.json()
    assert j["pdf_token"] is None and j["booking_url"].startswith("https://calendly.com/")
    con = sqlite3.connect(sqlite_sink)
    rec = json.loads(con.execute("SELECT record FROM leads ORDER BY received_at DESC").fetchone()[0]); con.close()
    assert rec["service"] == "free_zone_review" and rec["context"]["shared_inputs"] is False and rec["context"]["inputs"] == {} and rec["context"]["source"] == "website"


def test_changes_page_and_subscribe(monkeypatch, tmp_path):
    client = TestClient(app)
    for k in ["RESEND_API_KEY", "LEAD_EMAIL_TO", "LEAD_WEBHOOK_URL", "LEADS_SQLITE_PATH", "HUBSPOT_PORTAL_ID", "MS_TENANT_ID"]:
        monkeypatch.delenv(k, raising=False)
    r = client.get("/changes")
    assert r.status_code == 200
    assert "Small Business Relief extended" in r.text and "2026.2" in r.text
    # Nothing is collected when no destination is configured.
    r = client.post("/api/v1/subscribe", json={"email": "a@b.co", "topics": ["AE"], "consent_updates": True})
    assert r.status_code == 503
    monkeypatch.setenv("LEADS_SQLITE_PATH", str(tmp_path / "s.sqlite")); leads._hits.clear()
    r = client.post("/api/v1/subscribe", json={"email": "not-an-email", "topics": ["AE"], "consent_updates": True})
    assert r.status_code == 422
    r = client.post("/api/v1/subscribe", json={"email": "a@b.co", "topics": ["AE"], "consent_updates": False})
    assert r.status_code == 422
    r = client.post("/api/v1/subscribe", json={"email": "a@b.co", "topics": ["AE", "SA"], "consent_updates": True, "website": "spam"})
    assert r.status_code == 200 and r.json() == {"status": "received"}


def test_front_end_exports_are_pdf_only():
    client = TestClient(app)
    for path in ["/uae/corporate-tax", "/move/gb-to-uae", "/diagnose"]:
        html = client.get(path).text
        assert "Copy JSON" not in html and "Download JSON" not in html and 'id="btn-pdf"' in html
        assert "Book 30 minutes" in html


def test_gcc_vat_dates_and_sitemap():
    client = TestClient(app)
    from app.engine import gcc_compare
    j = gcc_compare.profiles()["jurisdictions"]
    assert j["SA"]["vat"]["since"] == "2020-07-01" and j["SA"]["vat"]["introduced"] == "2018-01-01"
    assert j["BH"]["vat"]["since"] == "2022-01-01" and j["BH"]["vat"]["introduced"] == "2019-01-01"
    r = client.get("/sitemap.xml")
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/xml") and "/changes" in r.text


def test_supabase_sink_posts_one_row(monkeypatch):
    for var in ("RESEND_API_KEY", "LEAD_WEBHOOK_URL", "HUBSPOT_PORTAL_ID", "HUBSPOT_FORM_GUID", "LEADS_SQLITE_PATH", "MS_TENANT_ID"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("SUPABASE_URL", "https://abc.supabase.co/"); monkeypatch.setenv("SUPABASE_SERVICE_KEY", "service-key")
    calls = []

    class FakeResp:
        status_code = 201
        def raise_for_status(self): pass

    def fake_post(url, json=None, headers=None, timeout=None, **kw):
        calls.append((url, json, headers)); return FakeResp()
    monkeypatch.setattr(leads.httpx, "post", fake_post)
    leads._hits.clear()
    client = TestClient(app)
    r = client.post("/api/v1/leads", json={"name": "Test Person", "email": "t@example.com", "consent_contact": True, "interest": "working_paper",
                                            "context": {"calculator": "vat", "inputs": {"jurisdiction": "AE", "mode": "add", "amount": 1000}, "shared_inputs": True}})
    assert r.status_code == 200 and r.json()["delivery"] == {"supabase": "ok"}
    url, row, headers = calls[-1]
    assert url == "https://abc.supabase.co/rest/v1/leads" and headers["apikey"] == "service-key" and headers["Prefer"] == "return=minimal"
    assert row["kind"] == "enquiry" and row["calculator"] == "vat" and row["inputs"]["amount"] == 1000 and "pdf" not in row
    r = client.post("/api/v1/subscribe", json={"email": "t@example.com", "topics": ["AE"], "consent_updates": True})
    assert r.status_code == 200 and calls[-1][1]["kind"] == "subscription"


def test_hk_2026_27_and_india_2026_27_metadata():
    from app.engine import personal_tax
    rules = personal_tax.rules()["countries"]
    assert rules["HK"]["tax_year"].startswith("2026/27") and rules["HK"]["rules"]["allowance"]["parameters"]["allowance"] == 145000
    assert rules["HK"]["rules"]["one_off_reduction"]["parameters"]["cap"] == 0
    assert rules["IN"]["tax_year"].startswith("Tax year 2026-27")
    r = personal_tax.calculate(personal_tax.PersonalTaxInput(country="HK", gross_income=Decimal(600_000))).as_dict()
    assert not any("one-off" in s["label"] for s in r["trace"])


# ------------------------------------------------------------------ Arabic working paper ----
AR_CASES = [
    ("uae_corporate_tax", {"accounting_profit": 2000000, "revenue": 20000000, "is_free_zone_person": True, "elect_qfzp": True, "qualifying_income": 1000000,
                           "non_qualifying_revenue": 6000000, "brought_forward_losses": 100000, "net_interest_expense": 900000, "tax_ebitda": 2000000}),
    ("uae_corporate_tax", {"accounting_profit": 400000, "revenue": 2400000, "elect_small_business_relief": True, "prior_periods_within_threshold": "unknown"}),
    ("vat", {"jurisdiction": "SA", "mode": "return", "standard_rated_sales": 2000000, "exempt_sales": 500000, "standard_rated_purchases": 1200000, "annual_taxable_supplies": 400000}),
    ("ksa_zakat_income_tax", {"share_capital": 2000000, "book_net_profit": 500000, "current_liabilities": 3000000, "deducted_current_assets": 1200000, "net_fixed_assets": 1000000,
                              "total_current_assets": 2500000, "long_term_liabilities": 4000000, "total_non_current_assets": 3000000, "equity_year_end": 1800000, "saudi_gcc_ownership_pct": 60}),
    ("ksa_withholding_tax", {"payments": [{"category": "royalties", "amount": 400000, "treaty_rate": 0.075}, {"category": "technical_consulting", "amount": 300000, "grossed_up": True}]}),
    ("tax_exposure_diagnostic", {"profile": "personal", "answers": {"deadline": "yes", "cross_border": "yes", "residency": "unknown", "eligibility": "yes", "records": "no"}}),
]


@pytest.mark.parametrize("calculator,inputs", AR_CASES)
def test_arabic_working_paper_renders_fully_translated(calculator, inputs):
    assert pdf.arabic_available()
    missed: list = []
    data, res = pdf.render_pdf(calculator, inputs, lang="ar", missed=missed, prepared_for="QA")
    assert data[:5] == b"%PDF-" and len(data) > 8000
    assert b"IBMPlexSansArabic" in data or b"PlexSansArabic" in data          # the Arabic face is embedded
    assert missed == [], f"untranslated in the Arabic paper: {sorted(set(missed))[:5]}"
    en, _ = pdf.render_pdf(calculator, inputs, prepared_for="QA")
    assert b"PlexSansArabic" not in en                                         # the English paper is untouched


def test_arabic_paper_falls_back_to_english_where_no_arabic_page_exists():
    data, _ = pdf.render_pdf("move_to_uae", {"origin": "GB", "gross_income": 75000}, lang="ar")
    assert data[:5] == b"%PDF-" and b"PlexSansArabic" not in data


def test_bracket_mirroring_follows_direction():
    assert pdf._mirror_brackets("يخصم: أرباح (أساس التحقق)") == "يخصم: أرباح )أساس التحقق("          # Arabic inside: mirrored
    assert pdf._mirror_brackets("المادة 29(2)(ب)") == "المادة 29)2()ب("                                  # digits inside an Arabic line: mirrored
    assert pdf._mirror_brackets("min(100,000, 75% x 2,055,000)") == "min(100,000, 75% x 2,055,000)"     # Latin run: untouched


def test_pdf_api_accepts_language_and_names_the_file(no_sink):
    r = client.post("/api/v1/pdf", json={"calculator": "vat", "inputs": {"jurisdiction": "AE", "mode": "add_vat", "amount": 1000}, "lang": "ar"})
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf" and "vat-ar.pdf" in r.headers["content-disposition"]
    r = client.post("/api/v1/pdf", json={"calculator": "vat", "inputs": {"jurisdiction": "AE", "mode": "add_vat", "amount": 1000}})
    assert "vat.pdf" in r.headers["content-disposition"]
    assert client.post("/api/v1/pdf", json={"calculator": "vat", "inputs": {}, "lang": "fr"}).status_code == 422


# ------------------------------------------------------------ visitor acknowledgement ----
def test_acknowledgement_content_and_safety():
    rec = {"name": "Aisha Al Mansoori", "email": "a@b.co", "service": "", "context": {"inputs": {}}}
    dl = [{"key": "ct_return", "title": "Corporate Tax return and payment", "due_date": "2027-09-30", "rule": "Due within 9 months of the end of the tax period."}]
    subject, html = leads.acknowledgement(rec, title="UAE Corporate Tax", has_pdf=True, deadlines=dl, whatsapp="971506873135", page_url="https://tax.obliqueconsult.com/uae/corporate-tax")
    assert subject == "Your working paper: UAE Corporate Tax"
    assert "Hello Aisha," in html and "30 September 2027" in html and "calendly.com/alina-obliqueconsult/30min" in html and "wa.me/971506873135" in html
    assert 'reply with "delete"' in html.replace("&quot;", '"') or "delete" in html
    # nothing the visitor typed is echoed, and a name that is really a link or a sentence is dropped
    spam = {"name": "Visit http://evil.example now <b>win</b>", "email": "v@victim.co", "service": "", "message": "BUY NOW", "context": {"inputs": {}}}
    _, html2 = leads.acknowledgement(spam, title="", has_pdf=False)
    assert "evil.example" not in html2 and "BUY NOW" not in html2 and "<b>win" not in html2 and "Hello," in html2
    assert leads.first_name("  María-José O'Neil ") == "María-José" and leads.first_name("x@y.z") == "" and leads.first_name("Agent 47") == ""
    # Arabic
    s_ar, h_ar = leads.acknowledgement(rec, title="KSA Zakat and Income Tax", has_pdf=True, lang="ar", deadlines=[{"title": "Zakat return and payment", "due_date": "2027-04-30", "rule": "Due within 120 days of the end of the year."}])
    assert 'dir="rtl"' in h_ar and "30 أبريل 2027" in h_ar and "ورقة العمل" in s_ar and "إقرار الزكاة وسدادها" in h_ar
    # subscription
    sub = leads.make_subscription_record(leads.SubscribeInput(email="a@b.co", topics=["AE", "SA"], consent_updates=True), "1.2.3.4")
    s3, h3 = leads.acknowledgement(sub)
    assert s3 == "You are on the rule-change list" and "AE, SA" in h3 and "stop" in h3


def test_acknowledgement_limits_and_switch(m365_sink, monkeypatch):
    leads._ack_hits.clear(); leads._hits.clear()
    monkeypatch.setenv("LEAD_RATE_LIMIT_PER_HOUR", "50")
    body = dict(LEAD, email="flood@example.com")
    statuses = [client.post("/api/v1/leads", json=body).json()["delivery"].get("visitor_email") for _ in range(4)]
    assert statuses == ["ok", "ok", "ok", "limited"]                       # the fourth to the same address in a day is not sent
    monkeypatch.setenv("LEAD_AUTOREPLY", "off")
    r = client.post("/api/v1/leads", json=dict(LEAD, email="other@example.com")).json()
    assert "visitor_email" not in r["delivery"] and r["emailed"] is False and "We will be in touch" in r["message"]


def test_no_acknowledgement_without_a_mailbox(sqlite_sink):
    r = client.post("/api/v1/leads", json=LEAD).json()
    assert r["delivery"] == {"sqlite": "ok"} and r["emailed"] is False


def test_acknowledgement_failure_never_blocks_the_enquiry(m365_sink, monkeypatch):
    leads._ack_hits.clear()
    def boom(*a, **k): raise RuntimeError("smtp down")
    monkeypatch.setattr(leads, "_send_mail", boom)
    r = client.post("/api/v1/leads", json=dict(LEAD, email="x1@example.com"))
    assert r.status_code == 200 and r.json()["delivery"]["m365"] == "ok" and r.json()["delivery"]["visitor_email"].startswith("failed")


# -------------------------------------------------------------------- filing deadlines ----
def test_filing_deadlines_are_computed_from_the_period():
    from datetime import date
    from app.engine import ksa_wht, ksa_zakat, uae_ct, vat
    from app.engine.core import add_months, end_of_next_month
    assert add_months(date(2026, 12, 31), 9) == date(2027, 9, 30) and add_months(date(2027, 2, 28), 9) == date(2027, 11, 30)
    assert add_months(date(2026, 5, 31), 9) == date(2027, 2, 28) and add_months(date(2026, 3, 15), 9) == date(2026, 12, 15)
    assert end_of_next_month(date(2027, 3, 31)) == date(2027, 4, 30) and end_of_next_month(date(2026, 12, 31)) == date(2027, 1, 31)
    d = uae_ct.calculate(uae_ct.UAECorporateTaxInput(accounting_profit=1, revenue=1, period_end="2026-12-31")).as_dict()["deadlines"][0]
    assert d["due_date"] == "2027-09-30" and d["rule_id"] == "ae.ct.filing"
    assert uae_ct.calculate(uae_ct.UAECorporateTaxInput(accounting_profit=1, revenue=1)).as_dict()["deadlines"] == []
    assert vat.calculate(vat.VATInput(mode="return", period_end="2027-03-31")).as_dict()["deadlines"][0]["due_date"] == "2027-04-28"          # UAE: 28th day after
    assert vat.calculate(vat.VATInput(jurisdiction="SA", mode="return", period_end="2027-03-31")).as_dict()["deadlines"][0]["due_date"] == "2027-04-30"  # KSA: end of next month
    assert vat.calculate(vat.VATInput(mode="add_vat", amount=5)).as_dict()["deadlines"] == []
    z = ksa_zakat.calculate(ksa_zakat.KSAZakatInput(share_capital=1, year_end="2026-12-31")).as_dict()
    assert z["deadlines"][0]["due_date"] == "2027-04-30" and any(r["rule_id"] == "sa.zakat.filing" for r in z["rules"])        # 31 + 28 + 31 + 30 = 120 days
    assert ksa_zakat.calculate(ksa_zakat.KSAZakatInput(share_capital=1, year_end="2027-12-31")).as_dict()["deadlines"][0]["due_date"] == "2028-04-29"   # leap year
    assert "due_date" not in ksa_zakat.calculate(ksa_zakat.KSAZakatInput(share_capital=1, year_end="")).as_dict()["deadlines"][0]
    w = ksa_wht.calculate(ksa_wht.KSAWHTInput(payments=[{"category": "royalties", "amount": 1}], payment_date="2026-12-20")).as_dict()
    assert w["deadlines"][0]["due_date"] == "2027-01-10"


def test_deadline_appears_in_pdf_page_and_team_summary(m365_sink):
    leads._ack_hits.clear(); leads._hits.clear()
    data, res = pdf.render_pdf("uae_corporate_tax", {"accounting_profit": 1000000, "revenue": 5000000, "period_end": "2026-12-31"})
    assert res["deadlines"][0]["due_date"] == "2027-09-30"
    missed: list = []
    pdf.render_pdf("ksa_zakat_income_tax", {"share_capital": 1000000, "year_end": "2026-12-31", "saudi_gcc_ownership_pct": 60, "book_net_profit": 100}, lang="ar", missed=missed)
    assert missed == []
    r = client.post("/api/v1/leads", json=dict(LEAD, email="dl@example.com", context=dict(LEAD["context"], inputs=dict(LEAD["context"]["inputs"], period_end="2026-12-31"))))
    notif = m365_sink[1][1]["json"]["message"]["body"]["content"]
    assert "Corporate Tax return and payment due 2027-09-30" in notif                # the team sees the date to follow up before
    assert "30 September 2027" in m365_sink[3][1]["json"]["message"]["body"]["content"]   # and the visitor is told in plain words
    html = client.get("/ksa/zakat-income-tax").text
    assert 'name="year_end"' in html and 'id="deadlines"' in html


# ------------------------------------------------------------------ redesigned working paper ----
def test_working_paper_explanations_match_the_rule_files():
    """The plain-language notes quote rates, thresholds and due dates. Each one must equal the rule parameter."""
    from app.engine.core import load_rules
    ae, sa = load_rules("ae")["rules"], load_rules("sa")["rules"]
    text = {k: " ".join(points) for k, (_, points) in pdf.EXPLAINERS.items()}
    assert set(pdf.EXPLAINERS) == (set(pdf.REGISTRY) - {"vat", "tax_exposure_diagnostic"}) | {"vat_AE", "vat_SA"}

    ct = ae["corporate_tax"]
    assert f"AED {ct['standard_rate']['parameters']['zero_rate_threshold']:,}" in text["uae_corporate_tax"]                    # AED 375,000
    assert f"{ct['standard_rate']['parameters']['rate_above_threshold']:.0%} on the amount above" in text["uae_corporate_tax"]   # 9%
    assert ct["small_business_relief"]["parameters"]["revenue_threshold"] == 3_000_000 and "AED 3 million" in text["uae_corporate_tax"]
    assert f"{ct['qualifying_free_zone_person']['parameters']['non_qualifying_rate']:.0%} on other taxable income" in text["uae_corporate_tax"]
    assert f"within {ct['filing']['parameters']['months_after_period_end']} months" in text["uae_corporate_tax"]

    for key, rules, cur in (("vat_AE", ae["vat"], "AED"), ("vat_SA", sa["vat"], "SAR")):
        assert f"is {rules['standard_rate']['parameters']['standard_rate']:.0%}." in text[key]                                   # 5% and 15%
        assert f"{cur} {rules['registration_thresholds']['parameters']['mandatory']:,}" in text[key]
        assert f"{cur} {rules['registration_thresholds']['parameters']['voluntary']:,}" in text[key]
    assert f"{ae['vat']['filing']['parameters']['days_after_period_end']}th day" in text["vat_AE"]
    assert sa["vat"]["filing"]["parameters"]["end_of_following_month"] is True and "last day of the month after" in text["vat_SA"]

    z = sa["zakat"]["rate"]["parameters"]
    assert f"Zakat is {z['hijri_rate']:.1%}" in text["ksa_zakat_income_tax"] and f"{z['gregorian_rate']:.6%}" in text["ksa_zakat_income_tax"]
    assert f"Income tax is {sa['income_tax']['standard_rate']['parameters']['rate']:.0%}" in text["ksa_zakat_income_tax"]
    assert f"within {sa['zakat']['filing']['parameters']['days_after_year_end']} days" in text["ksa_zakat_income_tax"]
    assert sa["income_tax"]["filing"]["parameters"]["days_after_year_end"] == sa["zakat"]["filing"]["parameters"]["days_after_year_end"]

    cats = sa["withholding_tax"]["rates"]["parameters"]["categories"]
    assert {cats[c]["rate"] for c in ("dividends", "interest", "rent")} == {0.05} and "5% on dividends, interest and rent" in text["ksa_withholding_tax"]
    assert f"{cats['royalties']['rate']:.0%} on royalties" in text["ksa_withholding_tax"]
    assert f"{cats['management_fees']['rate']:.0%} on management fees" in text["ksa_withholding_tax"]
    assert f"first {sa['withholding_tax']['filing']['parameters']['day_of_following_month']} days" in text["ksa_withholding_tax"]


def test_working_paper_inputs_read_like_the_form():
    rows = dict(pdf._input_rows({"accounting_profit": "1500000", "revenue": "12000000.50", "period_end": "2026-12-31", "prior_periods_within_threshold": "unknown",
                                 "scope_confirmed": True, "special_regime": "no", "exempt_income": "0", "is_free_zone_person": False}))
    assert rows == {"Accounting profit before tax": "1,500,000", "Revenue for the period": "12,000,000.5", "Tax period end": "31 December 2026",
                    "Was revenue AED 3m or less in every previous tax period?": "Not sure", "My facts fit this calculator.": "Yes",
                    "Any special regime, exemption or relief not covered above?": "No"}
    # Options that belong to another country are left out; the country is named in full.
    assert dict(pdf._input_rows({"country": "GB", "gross_income": "75000", "us_person": True, "childless": True, "cpf_member": False})) == \
        {"Country": "United Kingdom", "Annual gross employment income": "75,000"}
    assert "US citizen or green-card holder" in dict(pdf._input_rows({"country": "US", "gross_income": "200000", "us_person": True}))


def test_working_paper_is_branded_and_says_who_we_are():
    data, res = pdf.render_pdf("uae_corporate_tax", {"accounting_profit": 1500000, "revenue": 12000000}, prepared_for="QA")
    assert b"Inter-SemiBold" in data and b"Helvetica-Bold" not in data          # the brand typeface is embedded, not the PDF default
    assert pdf._svg("logo-wordmark.svg", 10) is not None and pdf._svg("logo-mark.svg", 10) is not None
    about, call_box = pdf._about("uae_corporate_tax", res)
    assert len(about) >= 6 and call_box is not None
    assert pdf.BOOKING_URL == leads.BOOKING_URL                                 # the paper and the emails send people to the same diary
    assert all(points and len(points) <= 6 for _, points in pdf.EXPLAINERS.values())

