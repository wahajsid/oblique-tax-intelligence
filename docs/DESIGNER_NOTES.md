# Notes for the designer: linking the tax tools into obliqueconsult.com

Prepared 7 December 2026 from a scan of the live site. This is the detail for the tax tools. The overall plan for the tax tools and the tax game together, with dates, is in `DESIGNER_PLAN.md`. Replace `tax.obliqueconsult.com` if the tools sit at a different address.

## What this is

Oblique now has a second set of tools, built and hosted separately from Framer, at `tax.obliqueconsult.com`. They go deeper than the quick calculators on `/free-tools`: a full line-by-line working paper, a PDF, the filing deadline, Arabic, and a short enquiry form.

**Nothing needs to be built in Framer.** Every item below is a link, a row in an existing list, or one new band. Please reuse the components already on the site.

## Three rules

1. **Links only, same tab.** Do not embed the tools in an iframe; they block framing for security. The tools have their own "Work With Oblique" and `obliqueconsult.com` links back.
2. **Keep the `utm_source` on every link exactly as written.** It is how we see which page sent each visitor. The tools read `utm_source` only.
3. **Do not rebuild these calculators in Framer.** The quick tools stay as they are; these links are the step up from them.

## The badge

The tool rows already carry "Tool by OBCO" (blue) and "Tool by Hysaab" (yellow). Please add a third badge in the same style:

> **Full working paper**

Suggested colour: the dark ink `#0b0d12` with white text, or the brand green. Use it on every row that links to `tax.obliqueconsult.com`.

## Placements, in priority order

### 1. `/free-tools`: a new first group

Above "Corporate Tax and Transfer Pricing", add a group using the existing row component.

**Group title:** Full working papers
**Count line:** 7 free tools
**Intro line (optional):** Line-by-line working, a PDF and the filing deadline. Free, no sign-up.

| Row title | Link |
|---|---|
| UAE Corporate Tax: full computation | `https://tax.obliqueconsult.com/uae/corporate-tax?utm_source=site-free-tools` |
| Move to the UAE: what it really saves | `https://tax.obliqueconsult.com/move?utm_source=site-free-tools` |
| GCC tax comparison: six countries, one business | `https://tax.obliqueconsult.com/gcc/compare?utm_source=site-free-tools` |
| Tax exposure diagnostic: ten questions | `https://tax.obliqueconsult.com/diagnose?utm_source=site-free-tools` |
| Saudi zakat and income tax: full base | `https://tax.obliqueconsult.com/ksa/zakat-income-tax?utm_source=site-free-tools` |
| Saudi withholding tax with treaty rates | `https://tax.obliqueconsult.com/ksa/withholding-tax?utm_source=site-free-tools` |
| Income tax by country: UK, US, India and five more | `https://tax.obliqueconsult.com/personal-tax?utm_source=site-free-tools` |

### 2. One line under the result on each quick tool

This is the most valuable placement: the visitor has just calculated. Directly under the result box, above "Sources", add one line in body text with an arrow link.

| Page | Line | Link |
|---|---|---|
| `/free-tools/uae-corporate-tax-calculator` | Need the full computation? Adjustments, reliefs, the Free Zone test, your filing deadline and a PDF working paper. | `https://tax.obliqueconsult.com/uae/corporate-tax?utm_source=site-tool-ct` |
| `/free-tools/uae-small-business-relief-checker` | See the relief applied to a full computation, with a PDF. | `https://tax.obliqueconsult.com/uae/corporate-tax?example=small&utm_source=site-tool-sbr` |
| `/free-tools/uae-free-zone-de-minimis-calculator` | Run the whole Free Zone computation, with a PDF. | `https://tax.obliqueconsult.com/uae/corporate-tax?example=freezone&utm_source=site-tool-deminimis` |
| `/free-tools/uae-tax-loss-calculator` | See the losses inside a full computation, with a PDF. | `https://tax.obliqueconsult.com/uae/corporate-tax?example=losses&utm_source=site-tool-losses` |
| `/free-tools/uae-interest-limitation-calculator` | See the interest cap inside a full computation, with a PDF. | `https://tax.obliqueconsult.com/uae/corporate-tax?utm_source=site-tool-interest` |
| `/free-tools/uae-vat-calculator` | Preparing a return? Build the period return with reverse charge and partial exemption. | `https://tax.obliqueconsult.com/vat?example=return&utm_source=site-tool-vat` |
| `/free-tools/uae-vat-registration-checker` | Registered? Build your first period return. | `https://tax.obliqueconsult.com/vat?example=return&utm_source=site-tool-vat-reg` |
| `/free-tools/uae-e-invoicing-deadline-checker` | Check the rest of your tax exposure in ten questions. | `https://tax.obliqueconsult.com/diagnose?utm_source=site-tool-einvoicing` |

### 3. Top navigation

"Free Tools" is only in the footer today. Please add it to the top bar between **Articles** and **Contact Us**, linking to `/free-tools`. Add it to the mobile menu too. This keeps one front door for all tools.

### 4. Home page

Two changes.

**a. Hero:** add a second button beside "View Our Services".
Label: **Free tax tools** · Link: `/free-tools` · Style: the outline button.

**b. New band**, directly above "Services We Offer". Three cards in the style of the service cards.

**Heading:** What are you deciding?

| Card title | Card line | Link |
|---|---|---|
| Check my business tax | UAE Corporate Tax, VAT, Saudi zakat. The number, then what is still open. | `https://tax.obliqueconsult.com/start/business?utm_source=site-home` |
| Expand across the GCC | Compare six countries. Price a UAE–Saudi deal. | `https://tax.obliqueconsult.com/start/gcc?utm_source=site-home` |
| Plan my move to the UAE | Your tax at home against 0% here. | `https://tax.obliqueconsult.com/move?utm_source=site-home` |

Button label on each card: **Start**

### 5. Service pages: one row at the top of each tools block

Each service page already has a "Calculators and Tools" list. Add one row at the top with the "Full working paper" badge.

| Page | Row title | Link |
|---|---|---|
| `/services/corporate-tax` | Corporate Tax: full computation and PDF | `https://tax.obliqueconsult.com/uae/corporate-tax?utm_source=site-services-corporate-tax` |
| `/services/corporate-tax-compliance` and `-ae` | Corporate Tax: full computation and filing deadline | `https://tax.obliqueconsult.com/uae/corporate-tax?utm_source=site-services-ct-compliance` |
| `/services/vat` | VAT period return with working paper | `https://tax.obliqueconsult.com/vat?example=return&utm_source=site-services-vat` |
| `/services/transfer-pricing` | Cross-border exposure diagnostic | `https://tax.obliqueconsult.com/diagnose?profile=gcc&utm_source=site-services-tp` |
| `/services/e-invoicing` | Tax exposure diagnostic | `https://tax.obliqueconsult.com/diagnose?utm_source=site-services-einvoicing` |
| `/services/corporate-services` | GCC tax comparison: six countries | `https://tax.obliqueconsult.com/gcc/compare?utm_source=site-services-corporate` |
| `/services/accounting`, `/services/risk-finance-advisory`, `/services/finance-transformation` | Tax exposure diagnostic: ten questions | `https://tax.obliqueconsult.com/diagnose?utm_source=site-services-<page>` |
| `/launchpad-program` (Free Tools for UAE Startups) | Your first-year Corporate Tax, worked through | `https://tax.obliqueconsult.com/uae/corporate-tax?example=small&utm_source=site-launchpad` |

### 6. Articles: one call-out box each

Articles have no link to a tool today. Please add a small boxed call-out before the "Frequently Asked Questions" heading. One sentence and one arrow link.

| Article | Call-out | Link |
|---|---|---|
| `/uae-corporate-tax-small-business-relief` | Test Small Business Relief on your own numbers. | `https://tax.obliqueconsult.com/uae/corporate-tax?example=small&utm_source=site-article-sbr` |
| `/corporate-tax-return-filing-uae` | See your return deadline and add it to your calendar. | `https://tax.obliqueconsult.com/uae/corporate-tax?utm_source=site-article-ct-return` |
| `/corporate-tax-registration-uae` | Registered? Work out your first Corporate Tax bill. | `https://tax.obliqueconsult.com/uae/corporate-tax?utm_source=site-article-ct-registration` |
| `/mainland-vs-free-zone-company-uae` | Compare the tax: run the Free Zone test. | `https://tax.obliqueconsult.com/uae/corporate-tax?example=freezone&utm_source=site-article-mainland-fz` |
| `/does-uae-corporate-tax-apply-to-free-zone-companies` | Run the Free Zone test on your numbers. | `https://tax.obliqueconsult.com/uae/corporate-tax?example=freezone&utm_source=site-article-free-zone` |
| `/difc-vs-adgm-financial-free-zone`, `/adgm-vs-mainland-uae-tax-compliance` | Run the Free Zone test on your numbers. | `https://tax.obliqueconsult.com/uae/corporate-tax?example=freezone&utm_source=site-article-<slug>` |
| `/new-company-compliance-checklist-uae` | Find what applies to you in ten questions. | `https://tax.obliqueconsult.com/diagnose?utm_source=site-article-checklist` |
| `/company-redomiciliation-uae` | Compare the six Gulf states for your business. | `https://tax.obliqueconsult.com/gcc/compare?utm_source=site-article-redomiciliation` |
| `/corporate-tax-gcc-comparison`, `/global-tax-regulatory-shifts-in-the-gcc` | Compare with your own figures. | `https://tax.obliqueconsult.com/gcc/compare?utm_source=site-article-<slug>` |
| `/uae-tax-residency-certificate`, `/tax-residency-certificate-in-dubai` | See what a move to the UAE really saves. | `https://tax.obliqueconsult.com/move?utm_source=site-article-<slug>` |
| `/uae-corporate-tax-freelancers-natural-persons` | See what you would owe. | `https://tax.obliqueconsult.com/uae/corporate-tax?example=small&utm_source=site-article-freelancers` |
| `/uae-participation-exemption-article-23`, `/5-non-deductible-business-expenses`, `/uae-corporate-tax-groups` | Put it through a full computation. | `https://tax.obliqueconsult.com/uae/corporate-tax?utm_source=site-article-<slug>` |
| `/faqs-on-vat-in-the-uae`, `/how-to-correct-vat-errors-and-make-adjustments` | Rebuild the period return. | `https://tax.obliqueconsult.com/vat?example=return&utm_source=site-article-<slug>` |
| `/zatca-e-invoicing-phase-2`, `/zatca-e-invoicing-saudi-arabia` | Saudi VAT, zakat and withholding calculators. | `https://tax.obliqueconsult.com/ksa/zakat-income-tax?utm_source=site-article-<slug>` |
| `/taxation-in-bahrain` | Bahrain against the rest of the Gulf. | `https://tax.obliqueconsult.com/guides/BH?utm_source=site-article-bahrain` |
| `/uae-transfer-pricing-guide` | Check your cross-border exposure. | `https://tax.obliqueconsult.com/diagnose?profile=gcc&utm_source=site-article-tp` |

### 7. Contact page

Above "Schedule a Consultation", one line:

> Not ready to talk? Start with the ten-question diagnostic.

Link: `https://tax.obliqueconsult.com/diagnose?utm_source=site-contact`

### 8. Arabic pages

On the Arabic version of the site, insert `/ar` after the host for these six: home, UAE Corporate Tax, VAT, zakat, withholding and the diagnostic. Example: `https://tax.obliqueconsult.com/ar/uae/corporate-tax?utm_source=site-ar-free-tools`. The other tools are English only; link to them as written.

## Two things we need from you

1. **The Managing Director's headshot** used in "About the author", as a square image of at least 400 px. The tools show the same author card and currently display initials.
2. **A heads-up before any change to colours, fonts or the logo.** The tools copy the site's look by hand and do not update on their own.

## After publishing, please check

- Each link opens the right tool and the address still shows `utm_source=…`.
- Links with `?example=…` open with that example loaded.
- The new nav item appears on mobile.
- The Arabic links open right-to-left pages.
