# MarketLens: legal structure, tax and regulation

MarketLens only informs. It does not hold client money, lend, pay a yield or execute trades. Every figure below comes from the seed-round model (`modelo/MarketLens_Modelo_Financiero.xlsx`) or from the source named next to it. Sources were checked on 30 Nov 2026.

## 1. Investment advice (Ley del Mercado de Valores, art. 225)

Anyone who habitually and professionally gives *individualized* investment advice, analysis or recommendations on securities must register with the CNBV as an investment adviser. MarketLens stays outside that definition because:

- It runs the same calculations for every user, using only the public price history of the assets and dates the user picks.
- It never asks for income, goals, risk profile or holdings, so it cannot tailor anything to a person.
- Patterns and historical scenarios describe what the price already did. They do not say what to buy, sell or hold, or when.

**Features we will not build to stay outside art. 225:** recommendations or model portfolios based on a user's profile or holdings, and buy/sell alerts. If we ever offer them, we register with the CNBV first. This commitment is published in the terms (`/terminos`, section 2).

## 2. Market data license

Yahoo Finance data (used by the prototype) cannot be redistributed commercially, and our plans include CSV exports. Before charging, MarketLens moves to a licensed provider:

| Item | Provider and plan | Price | What it allows | Source |
|---|---|---|---|---|
| Display of prices in the app | Twelve Data, Business plan **Venture** | USD 149/month | External display of market data to app users (76 markets) | twelvedata.com/pricing-business |
| CSV exports of US stocks | Twelve Data add-on, US Equities external distribution | from USD 2,400/year | External distribution of US equities data | twelvedata.com/pricing-business |
| Mexican (BMV) prices | Twelve Data, approval required for non-US prices | reserve of USD 300/month until quoted | Pending written approval and quote | Twelve Data: "price data for regions outside the US needs additional approval for commercial use" |

The model carries all three in cost of revenue (about MXN 13,800/month at the FIX of 19.7268). Until the license is signed:

- Exports are for personal, non-commercial use only (terms, section 6).
- The public demo uses Yahoo Finance for evaluation only.

## 3. Personal data (LFPDPPP, DOF 20 March 2025)

- **Full privacy notice (art. 15)** at `/privacidad`. It covers:
  - Who is responsible: Emilio Rubio Pérez Ulloa and Arturo Soto Núñez, contact@marketlens.com.
  - What we collect: username, password hash, plan, usage, saved comparisons, cookies, the IP address in memory for 15 minutes, and the email given to Mercado Pago.
  - Why we collect it, and that there are no secondary purposes.
  - The only transfer: to Mercado Pago.
  - How to limit use or delete the account.
  - ARCO rights: we answer in 20 business days.
  - How we announce changes.
- **Short notice at sign-up (art. 16):** shown in the sign-up form. The account cannot be created without accepting it; the server records the version accepted and the date.

## 4. Consumer protection and terms

Terms and conditions are at `/terminos` and must be accepted at sign-up. They cover:

- **Price:** the total price with IVA included (LFPC art. 7 Bis). Plans cost MXN 249, 499 and 999 per month; revenue net of IVA is MXN 214.66, 430.17 and 861.21.
- **Renewal:** monthly automatic renewal through Mercado Pago.
- **Cancellation:** any time, keeping the plan until the end of the paid month.
- **Refunds:** no refunds for partial months; full refund of mistaken charges within 10 business days.
- **Complaints:** contact@marketlens.com, answered in 5 business days, with PROFECO as the next step.
- **Data use:** exports are for personal use only, as the data license requires.
- **No recommendation:** nothing in the app is a recommendation.

## 5. Company and taxes

| | S.A.S. | S.A.P.I. de C.V. |
|---|---|---|
| Who can own shares | Individuals only (LGSM art. 260) | Individuals or companies, including funds |
| Revenue cap | MXN 7,678,849.94 a year in 2026 (LGSM art. 260, DOF 26 Dec 2025) | None |
| Tax | ISR 30% (LISR art. 9), or RESICO while every shareholder is an individual and income is under MXN 35M (LISR art. 206) | ISR 30%; RESICO only under the same conditions |
| Investor protections | Limited | Bylaws can give share classes, vetoes, transfer limits and exit rules (LMV arts. 12 and 13) |
| Setup cost | Free online through the Secretaría de Economía portal | MXN 25,000–50,000 with a notary in CDMX (Praxium Consultores); MXN 40,000 in the model |

Against our own numbers:

- **The S.A.S. revenue cap:** net sales reach MXN 5.96M in 2031 and MXN 9.88M in 2032, so an S.A.S. would pass the cap in 2032.
- **Funds can't invest in an S.A.S.,** because only individuals can own its shares.

**Decision:** incorporate as a **S.A.P.I. de C.V.** before the seed round. The model therefore taxes profits at 30% (no RESICO) and amortizes tax losses first; no ISR is paid until the accumulated losses are used up.

## 6. Trademark and intellectual property

- **Trademark:** other software products already use the name "MarketLens".
  - **Before spending on the brand,** search IMPI's MARCia database for classes 36 (financial information services) and 42 (software as a service). If the name is taken in those classes, rename before launch.
  - **Filing cost:** MXN 2,813.77 per class online (MXN 3,126.41 with IVA at the window, 2026 tariff), so about MXN 5,628 for two classes. This is in the model's launch costs.
- **Code:** both founders assign the code and the brand to the company when it is incorporated.
- **Market data:** belongs to the providers. MarketLens only licenses it.
