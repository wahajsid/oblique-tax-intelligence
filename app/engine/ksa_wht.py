"""KSA withholding tax on payments to non-residents. Decimal arithmetic."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .core import Answer, CalculationResult, D, Deadline, Flag, TraceStep, ZERO, add_months, load_rules, rule

DEADLINE_NOTE = "Dates are counted from the period you entered. The authority can extend or change a deadline, and a date that falls on a weekend or public holiday may move to the next working day. Confirm on the authority's portal."

SCOPE_EXCLUDED = ("payments to a permanent establishment, mixed-nature contracts, treaty eligibility tests, "
                  "beneficial-ownership analysis and refund procedures.")


class WHTPayment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    category: str
    amount: Decimal = Field(..., ge=0)
    treaty_rate: Decimal | None = Field(None, ge=0, le=1)
    grossed_up: bool = False


class KSAWHTInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    payments: list[WHTPayment] = Field(..., max_length=50)
    payment_date: date | None = Field(None, description="Date the payments are made, used only to work out the filing deadline")
    scope_confirmed: bool = False
    special_regime: Answer = "unknown"

    @field_validator("payment_date", mode="before")
    @classmethod
    def _blank_date(cls, v: Any) -> Any:
        return None if v in ("", None) else v


def categories() -> dict:
    return rule("sa", "withholding_tax", "rates")["parameters"]["categories"]


def _rate(x) -> str:
    """7.5% stays 7.5%, 15% stays 15%, 7.75% stays 7.75%: never rounded to a whole number for display."""
    return (f"{Decimal(x) * 100:.4f}".rstrip("0").rstrip(".")) + "%"


def calculate(inp: KSAWHTInput) -> CalculationResult:
    data = load_rules("sa")
    r = rule("sa", "withholding_tax", "rates")
    cats = r["parameters"]["categories"]
    res = CalculationResult(calculator="ksa_withholding_tax", jurisdiction="SA", currency="SAR",
                            ruleset_version=data["ruleset_version"], inputs=inp.model_dump(mode="json"), outputs={})
    m = res.m
    res.assumptions += ["Payee is a non-resident without a permanent establishment in KSA.",
                        "Treaty relief, where entered, assumes the payee is the beneficial owner and treaty formalities are met."]
    total_wht = ZERO
    total_cost = ZERO
    lines = []
    for p in inp.payments:
        if p.category not in cats:
            raise ValueError(f"Unknown WHT category '{p.category}'. Valid: {', '.join(cats)}")
        statutory = D(cats[p.category]["rate"])
        applied = p.treaty_rate if p.treaty_rate is not None and p.treaty_rate < statutory else statutory
        if p.grossed_up:
            gross = p.amount / (1 - applied) if applied < 1 else p.amount
            wht = gross - p.amount
        else:
            gross = p.amount
            wht = gross * applied
        total_wht += wht
        total_cost += gross
        label = cats[p.category]["label"]
        res.add(TraceStep(f"{label}: WHT at {_rate(applied)}" + (" (treaty)" if applied != statutory else "") + (" grossed up" if p.grossed_up else ""),
                          m(wht), formula=f"{gross:,.2f} x {_rate(applied)}", rule_id=r["rule_id"], kind="tax"))
        lines.append({"category": p.category, "label": label, "gross": m(gross), "statutory_rate": float(statutory),
                      "applied_rate": float(applied), "wht": m(wht), "net_to_payee": m(gross - wht)})
        if p.treaty_rate is not None and p.treaty_rate < statutory:
            res.flag(Flag(f"treaty_{p.category}", "attention", f"Treaty rate applied to {label.lower()}",
                          "ZATCA allows treaty rates to be applied at source only where the payer holds the payee's tax residency certificate and files the required forms; otherwise pay at statutory rate and claim a refund.",
                          "Oblique manages treaty relief applications and refund claims."))
    res.add(TraceStep("Total withholding tax", m(total_wht), kind="tax"))
    res.outputs = {"lines": lines, "total_wht": m(total_wht), "total_cost_to_payer": m(total_cost),
                   "filing_note": "WHT return and payment due within the first 10 days of the month following payment."}
    if r["review_status"] != "verified":
        res.flag(Flag("wht_table_review", "info", "Rate table review status", r.get("verification_note", ""), None))
    r_file = rule("sa", "withholding_tax", "filing")
    how = "Due within the first 10 days of the month after payment."
    if inp.payment_date:
        nxt = add_months(date(inp.payment_date.year, inp.payment_date.month, 1), 1)
        res.add_deadline(Deadline("wht_return", "Withholding tax payment and monthly form", date(nxt.year, nxt.month, int(r_file["parameters"]["day_of_following_month"])).isoformat(),
                                  how, r_file["rule_id"], basis=f"Payment on {inp.payment_date.isoformat()}", note=DEADLINE_NOTE))
    else:
        res.add_deadline(Deadline("wht_return", "Withholding tax payment and monthly form", None, how, r_file["rule_id"], note="Enter the payment date to see the date."))
    res.apply_scope_gate(inp.scope_confirmed, inp.special_regime, SCOPE_EXCLUDED)
    return res
