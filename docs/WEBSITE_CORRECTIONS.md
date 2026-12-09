# Corrections to obliqueconsult.com: tax accuracy review, 7 December 2026

For the designer who looks after the Framer site. Each item gives the text on the live page today and the text to replace it with. Every rule below was checked against the official text on 7 December 2026, and every test was run on the live tools in a real browser.

The owner approved these corrections on 8 December 2026. The pages and calculators live in Framer, not in this repository, so nothing here has been changed on the website yet.

The designer's copy is the "Website corrections" tab of the shared designer document. If this file changes, change that tab too.

## How to use this file

1. Work through sections 1 to 5 in order. Text changes are marked "Now" and "Replace with". Copy the replacement text exactly.
2. Three calculators need more than text: a label and link on the Corporate Tax calculator (section 1), one new input on the de minimis calculator (section 2), and one new input on the Small Business Relief checker (section 3).
3. Each calculator section ends with a test table. Run those tests before publishing.
4. Arabic text is a draft. Hold it until an Arabic reviewer has passed it. The English changes do not need to wait.
5. Tell us when the changes are published. We will run every test in this file again on the live site.

## What was checked, and against what

| Point | Official source read | Result |
| --- | --- | --- |
| QFZP rates | Tax authority bulletin "Free Zone Person"; Cabinet Decision No. 100 of 2023, Article 5 | A QFZP pays 0% on Qualifying Income and 9% on all other taxable income. It gets no AED 375,000 band. |
| De minimis exclusions | Cabinet Decision No. 100 of 2023, Article 4(3) | Three kinds of revenue are left out of both total and non-qualifying revenue. See section 2. |
| Small Business Relief | Ministerial Decision No. 73 of 2023, Articles 2 and 3 | Revenue must not exceed AED 3,000,000 in the period and every previous period. A QFZP and a member of a large multinational group cannot elect. |
| E-invoicing penalties | Cabinet Decision No. 173 of 2026 and its table | Decision No. 106 of 2025 is repealed. New amounts and caps are in section 4. |
| E-invoicing dates | Ministerial Decision No. 244 of 2025, as amended by No. 66 of 2026 | Revenue of AED 50 million or more: provider by 30 October 2026, go-live by 1 January 2027. |
| Transfer pricing files | Ministry of Finance announcement of Ministerial Decision No. 97 of 2023 | Revenue of "at least" AED 200 million, or a group with "at least" AED 3.15 billion. |

Cabinet Resolution No. 44 of 2020 on country-by-country reporting was read on 9 December 2026. Its definition of a Multinational Enterprises Group uses consolidated revenue "equal to or more than AED 3,150,000,000" in the fiscal year immediately before the reporting year. Article 2 puts the reporting duty on an ultimate parent whose tax residence is in the UAE. Both match section 5. The live site was tested again the same day: nothing in this file has been published yet, and every result in the table below is unchanged.

## Live test results before any change

| Tool | Test | Expected | Live result |
| --- | --- | --- | --- |
| Corporate Tax calculator | Taxable income AED 400,000, standard rates | AED 2,250 | AED 2,250. Pass. |
| Corporate Tax calculator | QFZP, AED 100,000 of Permanent Establishment profit | AED 9,000 | No QFZP option. The tool shows AED 0. |
| De minimis | Revenue AED 12m including AED 2m of Permanent Establishment revenue, non-qualifying AED 550,000 | Breach by AED 50,000 | "Within", headroom AED 50,000. Fail: no way to leave out the AED 2m. |
| De minimis | Revenue AED 10m, non-qualifying AED 500,000 | Within | Within, headroom AED 0. Pass. |
| De minimis | Revenue AED 10m, non-qualifying AED 500,001 | Breach by AED 1 | Breached, over by AED 1. Pass. |
| Small Business Relief | Revenue exactly AED 3,000,000 | Can elect | Can elect. Pass. |
| Small Business Relief | Revenue AED 3,000,001 | Cannot elect | Cannot elect. Pass. |
| Small Business Relief | A previous period went over | Cannot elect | Cannot elect. Pass. |
| Small Business Relief | QFZP ticked | Cannot elect, no fallback to the bands | Cannot elect, then "The standard 0% band to AED 375,000 and 9% above still apply." Fail. |
| Small Business Relief | Period ending 31 Dec 2029 against 1 Jan 2030 | Eligible, then not eligible | Cannot be tested. The tool has no date input. |
| E-invoicing checker | Revenue AED 50 million or more | 30 October 2026 and 1 January 2027 | Both dates correct. Penalty text cites the repealed decision. |

## 1. QFZP rates and the Corporate Tax calculator

### Free zone guide: `/does-uae-corporate-tax-apply-to-free-zone-companies`

**Opening paragraph, last sentence.**

Now: "Everything else the same company earns — including most mainland-sourced income — is taxed at the standard 9% rate above the AED 375,000 threshold."

Replace with: "Everything else a QFZP earns, including most mainland-sourced income, is taxed at 9% from the first dirham. The 0% band on the first AED 375,000 does not apply to a QFZP. A free zone company that is not a QFZP is taxed like a mainland company: 0% on the first AED 375,000 of taxable income, then 9%."

Arabic page, same sentence.

Now: "أما باقي أرباح الشركة — بما في ذلك معظم الدخل المستمد من داخل الدولة (البر الرئيسي) — فيخضع للضريبة بنسبة القياسية البالغة 9% على ما يتجاوز حد 375,000 درهم إماراتي."

Replace with: "أما باقي دخل الشخص المؤهل في المنطقة الحرة، بما في ذلك معظم الدخل المستمد من البر الرئيسي، فيخضع للضريبة بنسبة 9% من أول درهم. ولا تنطبق عليه شريحة الـ0% على أول 375,000 درهم. أما شركة المنطقة الحرة التي ليست شخصاً مؤهلاً فتُعامل كشركات البر الرئيسي: 0% على أول 375,000 درهم من الدخل الخاضع للضريبة، ثم 9%."

The two later statements that a company which has lost QFZP status pays 9% above AED 375,000 are correct and stay.

### Mainland or free zone comparison: `/mainland-vs-free-zone-company-uae`

**Opening paragraph.**

Now: "A free zone company only pays 0% corporate tax on income that meets the Qualifying Free Zone Person rules. Everything else is taxed like a mainland company, at 9% above AED 375,000."

Replace with: "A free zone company pays 0% corporate tax only if it is a Qualifying Free Zone Person, and only on its qualifying income. A QFZP's other taxable income is taxed at 9% from the first dirham, with no AED 375,000 band. A free zone company that is not a QFZP is taxed like a mainland company: 0% up to AED 375,000, then 9%."

The comparison table is already right. The Arabic address for this page shows the English text, so it needs the same change, or a translation.

### Corporate Tax calculator: `/free-tools/uae-corporate-tax-calculator`

The calculator has no QFZP option. Decision: label it for standard-rate taxpayers and link to the full calculator, which already has a QFZP path. No QFZP path is to be built in Framer. This is a text change only.

1. Under the introduction, add: "For businesses taxed at the standard rates: mainland companies, and free zone companies that are not Qualifying Free Zone Persons. A Qualifying Free Zone Person pays 0% on qualifying income and 9% on its other taxable income with no AED 375,000 band, so this result does not apply to it. Use the full calculator." Link "Use the full calculator" to `https://tax.obliqueconsult.com/uae/corporate-tax?example=freezone&utm_source=site-tool-ct`.
2. "Two Rates" card, add a last sentence: "These bands do not apply to a Qualifying Free Zone Person."
3. "Small Business Relief" card, add a last sentence: "Qualifying Free Zone Persons and members of large multinational groups cannot elect."

Test after the change: taxable income AED 400,000 gives AED 2,250. The link opens the full calculator with the free zone example loaded.

This link is extra. The line under the result box in `docs/DESIGNER_NOTES.md` stays as it is.

## 2. Free zone de minimis calculator: `/free-tools/uae-free-zone-de-minimis-calculator`

Article 4(3) of Cabinet Decision No. 100 of 2023 leaves three kinds of revenue out of both total revenue and non-qualifying revenue:

- Revenue from immovable property in a free zone: transactions with a non-free zone person for commercial property, and transactions with anyone for property that is not commercial property.
- Revenue attributable to a domestic or foreign Permanent Establishment of the QFZP.
- Revenue from owning or exploiting intellectual property, except revenue related to qualifying income from qualifying intellectual property.

Decision: capture the exclusion as a third input.

1. Add an input after "Total revenue": "Revenue left out of the test (AED)". Helper text: "Permanent Establishment revenue, free zone property revenue taxed at 9%, and intellectual property revenue that is not qualifying income."
2. Rename the second input: "Non-qualifying revenue, not counting the revenue left out (AED)".
3. Calculation: revenue in the test = total revenue less revenue left out. Threshold = the lower of 5% of revenue in the test and AED 5,000,000. Breach when non-qualifying revenue is more than the threshold.
4. Result sentence: "The threshold is the lower of AED 5,000,000 and 5% of revenue in the test (AED X)."

5. The new input is optional and starts at 0. If it is more than total revenue, treat revenue in the test as 0 and show: "Revenue left out cannot be more than total revenue."

**"What Is Left Out" card.**

Now: "Some revenue is excluded from the test, such as income from qualifying commercial property in a free zone."

Replace with: "Three kinds of revenue are left out of both figures: Permanent Establishment revenue, free zone property revenue from commercial property dealt with non-free zone persons or from any non-commercial property, and intellectual property revenue that is not qualifying income."

**"Fail and Pay 9%" card.**

Now: "Fail the test and you lose Qualifying Free Zone Person status for that period and the next four, paying 9% on taxable income."

Replace with, under the title "Fail and Lose the 0% Rate": "Fail the test and you lose Qualifying Free Zone Person status for that period and the next four. You are then taxed under the ordinary Corporate Tax rules: 0% on the first AED 375,000 of taxable income and 9% above."

Tests after the change:

| Total revenue | Left out | Non-qualifying | Threshold | Result |
| --- | --- | --- | --- | --- |
| 12,000,000 | 2,000,000 | 550,000 | 500,000 | Breached, over by 50,000 |
| 12,000,000 | 2,000,000 | 500,000 | 500,000 | Within, headroom 0 |
| 12,000,000 | 0 | 550,000 | 600,000 | Within, headroom 50,000 |
| 200,000,000 | 0 | 5,000,001 | 5,000,000 | Breached, over by 1 |

Working: 12,000,000 less 2,000,000 is 10,000,000. 5% of 10,000,000 is 500,000. 550,000 less 500,000 is 50,000.

## 3. Small Business Relief

### Checker: `/free-tools/uae-small-business-relief-checker`

**Result when "Qualifying Free Zone Person" is ticked.**

Now: "Not eligible: Qualifying Free Zone Persons cannot elect. The standard 0% band to AED 375,000 and 9% above still apply."

Replace with: "Not eligible: a Qualifying Free Zone Person cannot elect Small Business Relief. It pays 0% on qualifying income and 9% on its other taxable income, with no AED 375,000 band."

The fallback sentence stays for the other three reasons: revenue over the limit, an earlier period over the limit, and membership of a large multinational group.

**Add a tax period end date.**

1. Add a required input: "Tax period end date".
2. Until a date is entered, show "Enter the tax period end date" in place of "Can elect" or "Cannot elect".
3. A period ending after 31 December 2029 gives: "Not eligible under current rules: the relief covers tax periods ending on or before 31 December 2029."
4. A period starting before 1 June 2023 is outside the relief.

**Two wording fixes.**

- Tick box now: "Member of an MNE group above the CbCR threshold (AED 3.15bn)". Replace with: "Member of a multinational group with consolidated revenue of AED 3.15bn or more".
- "Who Cannot Elect" card now says "above the country-by-country reporting threshold (AED 3.15 billion of consolidated revenue)". Replace with "with consolidated revenue of AED 3.15 billion or more".

Tests after the change:

| Revenue | Earlier periods within limit | Period end | QFZP | Result |
| --- | --- | --- | --- | --- |
| 3,000,000 | Yes | 31 Dec 2029 | No | Can elect |
| 3,000,001 | Yes | 31 Dec 2029 | No | Cannot elect |
| 3,000,000 | No | 31 Dec 2029 | No | Cannot elect |
| 3,000,000 | Yes | 1 Jan 2030 | No | Cannot elect |
| 3,000,000 | Yes | not entered | No | No result until a date is entered |
| 3,000,000 | Yes | 31 Dec 2029 | Yes | Cannot elect, with no mention of the 0% and 9% bands |

### Free zone guide: the Small Business Relief section

**Heading.** Now: "QFZP vs Small Business Relief: You Can't Have Both". Replace with: "Small Business Relief Is Not Available to a QFZP".

**First paragraph.**

Now: "…provided total revenue stays under AED 3,000,000 in both the current and prior period."

Replace with: "…provided revenue is AED 3,000,000 or less in the current tax period and in every previous tax period."

**Second paragraph.**

Now: "The catch for free zone businesses: electing SBR means being treated as having derived no qualifying income for that period, which forfeits QFZP status for the same period. For a free zone company with revenue under the SBR threshold and predominantly qualifying income, maintaining QFZP status is generally the stronger long-term position — but this should be assessed against your specific income mix, not assumed."

Replace with: "A Qualifying Free Zone Person cannot elect Small Business Relief. Ministerial Decision No. 73 of 2023 excludes QFZPs, and members of large multinational groups, from the relief. It is not a way to step out of QFZP status for one period. A free zone company that is not a QFZP can elect the relief if it meets the revenue test."

**Practical steps list.** Now: "Decide between QFZP and SBR deliberately, based on your actual income composition, not by default." Replace with: "Confirm whether you are a QFZP before you consider Small Business Relief. A QFZP cannot elect it."

**FAQ "Can I claim both Small Business Relief and QFZP status?"**

Now: "No. They are mutually exclusive within the same tax period — electing SBR means forfeiting QFZP status for that period."

Replace with: "No. A Qualifying Free Zone Person is not eligible for Small Business Relief. Only a free zone company that is not a QFZP can elect it, if it meets the revenue test."

**Arabic page.** Three changes:

1. The end date is out of date. Now: "تتوفر هذه التسهيلات للفترات الضريبية التي تنتهي في 31 ديسمبر 2026 أو قبله كإجراء انتقالي". Replace with: "تتوفر هذه التسهيلات للفترات الضريبية التي تنتهي في 31 ديسمبر 2029 أو قبله، بعد تمديدها بالقرار الوزاري رقم 131 لسنة 2026".
2. Second paragraph, replace with: "لا يحق للشخص المؤهل في المنطقة الحرة اختيار تسهيلات الأعمال الصغيرة. فالقرار الوزاري رقم 73 لسنة 2023 يستثني الأشخاص المؤهلين في المناطق الحرة وأعضاء المجموعات متعددة الجنسيات الكبيرة من هذه التسهيلات. وهي ليست وسيلة للخروج من صفة الشخص المؤهل لفترة واحدة. أما شركة المنطقة الحرة التي ليست شخصاً مؤهلاً فيمكنها اختيار التسهيلات إذا استوفت شرط الإيرادات."
3. FAQ answer, replace with: "لا. الشخص المؤهل في المنطقة الحرة غير مؤهل لتسهيلات الأعمال الصغيرة. ولا يمكن اختيارها إلا لشركة منطقة حرة ليست شخصاً مؤهلاً، إذا استوفت شرط الإيرادات."

## 4. E-invoicing

Cabinet Decision No. 173 of 2026 repeals Decision No. 106 of 2025. Its table:

| Violation | Penalty | Cap |
| --- | --- | --- |
| Not implementing e-invoicing, including not appointing an Accredited Service Provider; or a recipient not staying compliant | AED 5,000 for the first instance, then AED 5,000 for each month or part of a month that it continues | AED 50,000 in any 12 consecutive months |
| Not issuing and transmitting an e-invoice | AED 100 for each e-invoice | AED 5,000 per calendar month |
| Not issuing and transmitting an e-credit note | AED 100 for each e-credit note | AED 5,000 per calendar month |
| Not telling the provider about changes to registered data | AED 250 for each day or part of a day | AED 5,000 per calendar month |

Voluntary users are outside these penalties. One person acting as both issuer and recipient gets one penalty for the same violation.

### Deadline checker: `/free-tools/uae-e-invoicing-deadline-checker`

**Result paragraph, all three cohorts.**

Now: "Penalties under Cabinet Decision No. 106 of 2025: AED 5,000 for each month of late implementation, and AED 100 per invoice not issued in the required form, capped at AED 5,000 a month for each category."

Replace with: "Penalties under Cabinet Decision No. 173 of 2026: AED 5,000 for not implementing e-invoicing on time, including not appointing a provider, then AED 5,000 for each further month or part of a month, capped at AED 50,000 in any 12 consecutive months. Each e-invoice or e-credit note not issued costs AED 100, capped at AED 5,000 per calendar month for each."

**"Penalties Apply" card.**

Now: "Not implementing e-invoicing on time, including not appointing a provider, costs AED 5,000 a month."

Replace with: "Not implementing e-invoicing on time, including not appointing a provider, costs AED 5,000, then AED 5,000 for each further month or part of a month, up to AED 50,000 in any 12 consecutive months."

**Sources list.** Replace the Decision No. 106 line with:

- Label: "MoF: Cabinet Decision No. 173 of 2026 on violations and administrative penalties for the Electronic Invoicing System"
- Link: `https://mof.gov.ae/wp-content/uploads/2026/10/Cabinet-Decision-No.-173-of-2026-On-the-Violations-and-Administrative-Penalties-Resulting-from-Violation-of-the-Legislation-Regulating-the-Electronic-Invoicing-System_En.pdf`

The dates on the tool are correct for all three cohorts: 30 October 2026 and 1 January 2027; 31 March 2027 and 1 July 2027; 31 March 2027 and 1 October 2027 for government entities.

### Service page: `/services/e-invoicing`

The penalty sentence already cites Decision No. 173 and is right. Two small precision changes: "for each further month" becomes "for each further month or part of a month", and "in any 12 months" becomes "in any 12 consecutive months".

### Arabic

- The Arabic address of the deadline checker shows the tool in English. The dates it shows are the correct ones, but there is no Arabic copy to compare. Arabic for the two date labels: "عيّن مزوّد خدمة معتمداً في موعد أقصاه 30 أكتوبر 2026" and "الفوترة الإلكترونية إلزامية اعتباراً من 1 يناير 2027".
- The Arabic address of the e-invoicing service page shows older Arabic text about corporate tax, zakat and withholding tax. It has no e-invoicing dates or penalties at all. It needs an Arabic version of the current English page.
- Arabic for the penalty sentence: "بموجب قرار مجلس الوزراء رقم 173 لسنة 2026، تبلغ غرامة عدم تطبيق الفوترة الإلكترونية أو عدم تعيين مزوّد خدمة معتمد 5,000 درهم، ثم 5,000 درهم عن كل شهر إضافي أو جزء منه، بحد أقصى 50,000 درهم خلال أي 12 شهراً متتالياً."

## 5. Transfer pricing: `/services/transfer-pricing`

The introduction and the Master File card already say "or more". One FAQ answer still says "above".

**FAQ "Do small businesses need transfer pricing documentation?"**

Now: "Master and Local Files are only required above the AED 200 million or AED 3.15 billion thresholds."

Replace with: "Master and Local Files are only required at or above the thresholds: taxpayer revenue of AED 200 million or more, or membership of a multinational group with consolidated revenue of AED 3.15 billion or more, in the relevant tax period."

**"Master File and Local File" card.**

Now: "Required for revenue of AED 200 million or more, or group revenue of AED 3.15 billion or more. Submitted within 30 days of an FTA request."

Replace with: "Required where the taxpayer's revenue is AED 200 million or more, or it belongs to a multinational group with consolidated revenue of AED 3.15 billion or more, in the relevant tax period. Submitted within 30 days of an FTA request."

**"Transfer Pricing Disclosure Form" card.** Add a last sentence: "Its thresholds are separate from the Master File and Local File thresholds."

**"Country-by-Country Report" card.**

Now: "Filed annually by groups with consolidated revenue of AED 3.15 billion or more, under Cabinet Resolution No. 44 of 2020."

Replace with: "A separate rule, under Cabinet Resolution No. 44 of 2020. It applies to a multinational group whose ultimate parent is tax resident in the UAE and whose consolidated revenue was AED 3.15 billion or more in the preceding financial year."

The Arabic address of this page shows older Arabic text with no transfer pricing thresholds. It needs an Arabic version of the current English page.

## Also found

- The Arabic addresses of all four tools, and of the mainland or free zone comparison, show English text.
- The same calculator wording is in the `orbit-web` repository (`components/tools/calculators.tsx`). If that site publishes these tools too, it needs the same corrections.
- The full calculator at `tax.obliqueconsult.com` was checked against the same tests. It had two of the same gaps, now fixed: an input for revenue left out of the de minimis test, and a warning when Small Business Relief is applied with no tax period end date.

All Arabic text above is a draft and needs an Arabic reviewer.

## After publishing

Tell us the day the changes go live. We then repeat, in a real browser on the live site:

- The Corporate Tax calculator test in section 1.
- The four de minimis tests in section 2.
- The six Small Business Relief tests in section 3.
- The e-invoicing penalty text and source link in section 4, for all three cohorts.
- The transfer pricing wording in section 5.

Anything that does not match comes back to you with the page, the input and the result we saw.
