# Designer plan: the tax tools and the tax game on obliqueconsult.com

Prepared 7 December 2026 for the designer who looks after the Framer site.

## The short version

Oblique has two new products. Both are built and hosted by Oblique, outside Framer. The website's job is to send the right visitor to each one.

| | Tax tools | Tax game |
| --- | --- | --- |
| Address | `tax.obliqueconsult.com` | `play.obliqueconsult.com` |
| What it is | Calculators with a full working paper, a PDF and the filing deadline | A daily quiz: 10 Corporate Tax and 10 VAT questions, plus one document with an error to find |
| Who it is for | Owners, finance leads, people moving to the UAE | Finance staff, accountants, students |
| What it leads to | A booked call or an enquiry | A daily habit, a leaderboard, then a booked call on a weak topic |
| Goes live | As soon as the address is switched on | **Tuesday 15 December 2026** |
| Languages | English and Arabic | English |

**Nothing needs to be built in Framer.** Everything below is a link, a row in a list that already exists, a band made from existing components, or Framer's built-in Embed.

## Three rules for both

1. **Link to full pages. Never put them in a frame.** Both products refuse to load inside a frame, for security. The only things that can be embedded are the game's two small boxes in section 4.
2. **Keep the ending of every link exactly as written.** The `utm_source` part tells us which page sent each visitor. Tax tool links use `site-…`. Game links use `website`.
3. **Do not rebuild either product in Framer.** The quick calculators on `/free-tools` stay as they are. These links are the step up from them.

## 1. Where each product goes on the current site

One front door for everything free: **`/free-tools`**. The top menu gets a single new item, "Free Tools", and both products hang off that page. This keeps the menu short and puts the calculators and the game beside the 43 tools already there.

| Place on the site | Tax tools | Tax game |
| --- | --- | --- |
| Top menu | New item **Free Tools**, between Articles and Contact Us, to `/free-tools` | No separate item. It is reached through Free Tools. |
| `/free-tools` | New first group, **Full working papers**, 7 rows | New second group, **Learn and play**, 4 rows |
| Under each quick tool's result | One line: "Need the full computation?" | None |
| Home page hero | Second button, **Free tax tools**, to `/free-tools` | None |
| Home page, above "Services We Offer" | Band **What are you deciding?** with 3 cards | None |
| Home page, lower down | None | Band **Think you know UAE tax?** with the puzzle box and the leaderboard box |
| Service pages | One row at the top of "Calculators and Tools" | One line, **Test yourself**, on Corporate Tax and VAT only |
| Articles | One call-out box before the FAQ | One line after the FAQ on Corporate Tax and VAT articles |
| Contact page | One line above "Schedule a Consultation" | None |
| Footer | Already has Free Tools | Add **UAE Tax Game** |
| Arabic pages | Arabic links for six tools | None until the game has Arabic |

## 2. Order of work and dates

| When | What | Depends on |
| --- | --- | --- |
| Now | Tax tools: the `/free-tools` group, the menu item, and the line under each quick tool | `tax.obliqueconsult.com` being switched on with the two Hover records below. |
| Now | Tax tools: home band, service page rows, article call-outs, contact line, Arabic links | Same |
| By Mon 14 Dec | Game: the "Learn and play" group, footer link, home band with the two boxes | `play.obliqueconsult.com` being switched on. Before launch the boxes say "opens on 15 Dec 2026" by themselves, so they can be placed early. |
| Tue 15 Dec | Game launch. Nothing to change on the site: the boxes switch over at midnight UAE time. | None |
| Fri 1 Jan 2027 | Prizes start, if the legal check is done. Add the prize line in section 4. | Wahaj confirms prizes are on. |

## The two addresses are switched on

`https://tax.obliqueconsult.com` and `https://play.obliqueconsult.com` both work as of 7 December 2026. The four Hover records below are in place and must stay: removing one takes that address down.

| Type | Host | Value |
| --- | --- | --- |
| CNAME | `tax` | `c82fw7rd.up.railway.app` |
| TXT | `_railway-verify.tax` | `railway-verify=dd1bb0191f473529d78263c31f045f4d33e2147199c2401ae791e1d9023916d3` |
| CNAME | `play` | `eajahjab.up.railway.app` |
| TXT | `_railway-verify.play` | `railway-verify=3e1510cd82c8d9070449b7a7fc053cb223d30361534af23e3ae3dadd4ca9c267` |

- These records do not change the Framer site or the company's email.
- Every link placed on the website must use `tax.obliqueconsult.com` or `play.obliqueconsult.com`, never a `railway.app` address.
- The game shows sample questions until the first quiz on 15 December 2026.
- No email records are needed. For now both products send email from `obliqueintel.com`.

## 3. Tax tools: placements

The full list, with the wording and link for every row, is in **`docs/DESIGNER_NOTES.md`** in the same folder as this file. In priority order:

1. **`/free-tools`: new first group "Full working papers".** 7 rows using the existing row component.
2. **One line under the result on 8 quick tools.** The visitor has just calculated, so this is the most valuable placement.
3. **"Free Tools" in the top menu**, desktop and mobile.
4. **Home page:** a second hero button, and the band "What are you deciding?" with 3 cards.
5. **Service pages:** one row at the top of each "Calculators and Tools" list.
6. **Articles:** one boxed call-out before "Frequently Asked Questions".
7. **Contact page:** one line.
8. **Arabic pages:** the six tools that have Arabic.

**New badge.** Tool rows already carry "Tool by OBCO" and "Tool by Hysaab". Add a third in the same style, **Full working paper**, in dark ink `#0b0d12` with white text. Use it on every row that goes to `tax.obliqueconsult.com`.

## 4. Tax game: placements

### 4a. `/free-tools`: new second group "Learn and play"

Directly under "Full working papers". Same row component.

**Group title:** Learn and play
**Count line:** 4 free games
**Intro line:** Ten questions a day on UAE tax. Free, on your phone.
**Badge:** a fourth badge in the same style, **Daily game**, in aqua `#adebf2` with navy text `#141428`.

| Row title | Link |
| --- | --- |
| Daily Corporate Tax quiz: 10 questions, 3 minutes | `https://play.obliqueconsult.com/quiz/ct?utm_source=website` |
| Daily VAT quiz: 10 questions, 3 minutes | `https://play.obliqueconsult.com/quiz/vat?utm_source=website` |
| Spot the error: one tax document a day | `https://play.obliqueconsult.com/spot-the-error?utm_source=website` |
| Try 5 sample questions, no sign-in | `https://play.obliqueconsult.com/quiz/sample?utm_source=website` |

### 4b. Home page: one band

Place it below the services section, so the page reads: what we do, then a reason to come back tomorrow.

**Eyebrow:** Free, by Oblique
**Heading:** Think you know UAE tax? Prove it in 3 minutes.
**Line:** Ten Corporate Tax and ten VAT questions every day, with the rule behind every answer.
**Button:** Play today's quiz, to `https://play.obliqueconsult.com/?utm_source=website`

Beside or under the text, two Framer Embeds. Choose **URL**, not HTML.

| Box | URL | Size | Notes |
| --- | --- | --- | --- |
| Puzzle | `https://play.obliqueconsult.com/embed/spot-the-error` | Width 360 to 600, height 200 to 220, fixed | Shows today's date and the day's puzzle. |
| Leaderboard, dark | `https://play.obliqueconsult.com/embed/leaderboard` | Width 280 to 340, height 340, fixed | For navy or image sections. |
| Leaderboard, light | `https://play.obliqueconsult.com/embed/leaderboard?theme=light` | Same | For white sections. |

Each box has its own 16 px rounded corners. Leave the Embed's corner radius at 0 and its background transparent. On a phone, stack them at full column width and keep the heights.

The boxes only show on `obliqueconsult.com` addresses and inside Framer's own editor and preview. On any other address they are blank.

### 4c. Service pages: one line

Under the tools list on two pages only.

| Page | Line | Link |
| --- | --- | --- |
| `/services/corporate-tax` | Test yourself: today's 10 Corporate Tax questions. | `https://play.obliqueconsult.com/quiz/ct?utm_source=website` |
| `/services/vat` | Test yourself: today's 10 VAT questions. | `https://play.obliqueconsult.com/quiz/vat?utm_source=website` |

### 4d. Articles: one line after the FAQ

The tax tool call-out sits before the FAQ. The game line sits after it, so the two never compete.

| Articles | Line | Link |
| --- | --- | --- |
| Every Corporate Tax article | Think you have got it? Ten Corporate Tax questions, new every day. | `https://play.obliqueconsult.com/quiz/ct?utm_source=website` |
| Every VAT article | Think you have got it? Ten VAT questions, new every day. | `https://play.obliqueconsult.com/quiz/vat?utm_source=website` |

### 4e. Footer

Add **UAE Tax Game** beside Free Tools, to `https://play.obliqueconsult.com/?utm_source=website`.

### 4f. From 1 January, if prizes are on

Under the heading of the home band, add one line: **Monthly prizes, January to March: the top player wins an iPhone or Galaxy S26.** Link "See the standings" to `https://play.obliqueconsult.com/prizes?utm_source=website`. The leaderboard box switches to the prize standings by itself. Please wait for Wahaj's go-ahead before adding this line.

## 5. Design work on the two products themselves

These are not Framer tasks. They are places where a designer's eye would improve what we built. We build from your designs. Figma frames or annotated screenshots are both fine.

Both products already use the site's navy `#141428`, aqua `#adebf2`, near-black `#0b0d12`, the Satoshi typeface and the ob/co mark.

| # | What | Why | What we need from you |
| --- | --- | --- | --- |
| 1 | **One family look.** The tax tools open dark. The game follows the phone's light or dark setting. | A visitor moving between them should feel one brand. | A decision: dark first for both, or follow the device for both. One page showing a tool and a game screen side by side. |
| 2 | **The game on a desktop.** It is one phone-width column in the middle of the screen. | Many players will open it at work on a laptop. | A desktop layout for the home page and the question screen. |
| 3 | **The game's home page.** We rewrote the top: a headline, one main button, a sample-round button, then three cards. | It is the first screen every new player sees. | A pass on hierarchy and spacing, and one visual idea for the top. |
| 4 | **Share images.** Both products make their own link previews for LinkedIn and WhatsApp. | Most players will arrive from a shared link. | A 1200 × 630 template for each product, and the square 1080 × 1080 score card for the game. |
| 5 | **Home screen icon for the game.** | Players can add it to their phone like an app. | A 512 × 512 icon with safe margins, and a 192 × 192 version. |
| 6 | **One visual idea for the tax tools.** The site is typographic with no image. | It needs one memorable mark. | The options are listed in `docs/DESIGN_DIRECTION.md`. |
| 7 | **Icon set.** 8 to 12 line icons, 24 px grid, 1.6 px stroke. | For calculators, services and game modes. | The set, as SVG. |
| 8 | **Managing Director's headshot.** | The tools show an author card beside every result. It shows initials today. | A square image, at least 400 px. |

## 6. Please tell us before you change

- Colours, fonts or the logo on the main site. Both products copy the look by hand and do not update by themselves.
- The address of `/free-tools` or of any quick tool. The tax tools link back to them.

## 7. Checks after publishing

**Tax tools**

- Each link opens the right tool, and the address still shows `utm_source=site-…`.
- Links with `?example=…` open with that example loaded.
- The new menu item appears on a phone.
- The Arabic links open right-to-left pages.

**Game**

- Each link opens the game, and the address still shows `utm_source=website`.
- The leaderboard box fits at 340 high with nothing cut off, on desktop and on a phone.
- The puzzle box shows today's date in UAE time.
- Clicking either box opens the game in a new tab.
- No box causes sideways scrolling on a phone.

## 8. Tax accuracy corrections to existing pages

Separate from the two new products. A review on 7 December 2026 found wording and calculator gaps on existing pages: the free zone guide, the mainland or free zone comparison, the four quick tools for Corporate Tax, de minimis, Small Business Relief and e-invoicing, and the transfer pricing and e-invoicing service pages. The owner approved the corrections on 8 December 2026.

The exact text, the three calculator changes and the tests are in `docs/WEBSITE_CORRECTIONS.md`. This is an exception to rule 3 above: the quick calculators stay, but three of them need these fixes. Please do the English text first. It is wrong on the live site today.

## 9. Make the site easy for AI assistants to read

People now ask ChatGPT, Perplexity, Copilot and Gemini their tax questions, and those assistants quote websites. On
9 December four test searches on questions that do not name the firm did not show Oblique Consult once. Six steps fix
the parts that sit on the website:

1. Publish the tax corrections (section 8) first. Assistants repeat what a page says.
2. Replace `llms.txt` with the version in `docs/WEBSITE_LLMS.md`. It adds 27 pages, including the 11 free tools.
3. Add structured data: founder and subjects on the home page, one WebApplication block on each of the 11 tool pages,
   FAQ data on guides that contain questions, and breadcrumbs.
4. Lay out each guide so the answer comes first: a short answer, headings written as questions, a "Last reviewed"
   date, a named author and a small table of figures.
5. Add a short fixed paragraph under each tool: the rule, the figures and one worked example. The tools show nothing
   without JavaScript.
6. Remove `/404` from both sitemaps and show last-changed dates if Framer allows it.

The code to paste and the full replacement text are in the shared designer document, tab "AI readiness". Who does
what across the whole team is in `docs/AI_VISIBILITY_WHO_DOES_WHAT.pdf`.

## Where the detail lives

| Topic | File |
| --- | --- |
| Every tax tool row, line and link | `docs/DESIGNER_NOTES.md` in the tax tools repository |
| Tax accuracy corrections to existing pages and quick calculators | `docs/WEBSITE_CORRECTIONS.md` in the tax tools repository |
| Updated `llms.txt` for the main site, the page list that AI assistants read | `docs/WEBSITE_LLMS.md` in the tax tools repository |
| AI visibility: who does what, for the owner, marketing, the designer and reviewers | `docs/AI_VISIBILITY_WHO_DOES_WHAT.pdf` in the tax tools repository |
| Game boxes, sizes and troubleshooting | `docs/FRAMER.md` in the game repository |
| Design direction for the tax tools | `docs/DESIGN_DIRECTION.md` in the tax tools repository |
