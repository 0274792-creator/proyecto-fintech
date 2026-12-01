# BITACORA

## Entry 2026-08-27
- Goal: Build a defensible unit-economics model for the Wealthtech project.
- What the AI did: Reviewed the repository, identified the closest FinTech vertical, analyzed comparable pricing, constructed a bottom-up acquisition funnel and calculated CAC, ARPU, contribution margin, churn-based lifetime, LTV, LTV/CAC and payback.
- What I decided: Use a subscription-based base case of MXN 600/month, with the approved project assumptions and explicitly classify AUM metrics as not applicable because the platform does not manage or custody client assets.

## Entry 2026-08-27 - Presentation progress alignment
- Goal: Prepare presentation progress and align the presentation with the current project implementation and approved unit economics.
- What AI did: Organized the existing project information into a presentation structure, checked consistency with the repository, and separated implemented functionality, financial assumptions and calculated values.
- What I decided: Present the project as a Wealthtech investment analytics platform, keep the approved base-case unit economics, and clearly distinguish current implementation from future functionality.

## Base-case unit economics (from `modelo/MarketLens_Modelo_Financiero.xlsx`)
The model is the single source for these numbers; each input lives once in its Inputs tab with its source.
- Plan prices MXN 249 / 499 / 999 with IVA; mix 60/30/10 → average MXN 399 with IVA, ARPU net of IVA = MXN 343.97/month
- Contribution after Mercado Pago (2.89%) and support = MXN 287.43/month (83.6%)
- Monthly churn = 6% (ChartMogul 5.6%, Recurly B2C 6.5%) → customer lifetime 16.7 months
- LTV = MXN 4,791
- Blended CAC = MXN 1,496 in 2027, falling to MXN 555 in 2030 as content and university channels grow (paid social alone: MXN 4,875, so it stays capped)
- LTV/CAC 2027 = 3.2x; CAC payback = 5.2 months
- Gross margin rises from 38% (2027) to 77% (2030) once the fixed data license is spread
- EBITDA and net income turn positive in 2030; seed round MXN 4.6M (lowest cash point plus 20%)
- AUM = N/A (no custody)

## Entry 2026-08-27 - Documentation and evidence strengthening
- Goal: Strengthen technical documentation, prototype evidence, metric defense and presentation depth.
- What AI did: Audited and documented actual repository functionality, technical architecture, data pipeline, prototype evidence and financial metric explanations.
- What I decided: Keep the project positioned as a Wealthtech analytics/data prototype, preserve the approved financial model, and clearly distinguish implemented functionality from planned functionality.

## Entry 2026-10-27 - First functional MVP interface
- Goal: Replace the disliked visual mockup with a black interface, white outlines, a prominent animated logo, and real market-data CSV export.
- What AI did: Added a local Python web app with asset/date filters, Yahoo Finance queries, a real-data table and closing-price chart, and filtered CSV download. Added query-validation and data-normalization tests; verified a live GLD data query returned 21 rows for September 2026.
- What I decided: Keep the Wealthtech market-data scope and make the visual direction black with white borders and an animated brand mark. This is a local MVP, not a production or real-time investing product.
- Next product decisions: Review the dashboard appearance; decide whether the first release should retain CSV only or add Excel; decide which configured assets should be selected by default.

## Entry 2026-11-30 - Resubmission after FIN506 feedback
- Goal: Answer every point of the professor's feedback: problem on facts, data license, a sourced financial model, sign-in, privacy notice and terms, a public URL and a clearer deck.
- What AI did: Researched sources (CNBV, INEGI ENIF 2024, EF EPI, Twelve Data, Mercado Pago, Render, IMPI, LGSM/LISR, WordStream, Unbounce, ChartMogul, Recurly, Damodaran, Equidam, Yahoo Finance for comparables); rebuilt the Excel model with inputs in one tab, monthly users by channel, revenue net of IVA, data license and Mercado Pago in cost of revenue, cash flow under the P&L, three pre-money valuations and a ranked list of unsourced inputs; changed the app (comparison on the first screen, fewer disclaimers, plan cards by value, privacy notice and terms at sign-up, password rule).
- What we decided:
  - Replace the old MXN 600 ARPU, 4% churn and MXN 3,000 CAC with model outputs tied to the 249/499/999 plans. The 60/30/10 mix is ours and is listed as unsourced.
  - Use Twelve Data (Venture plus the US distribution add-on) as the licensed provider; keep Yahoo Finance only for the prototype.
  - Cap paid social at MXN 10,000/month, because its CAC alone (MXN 4,875) is above the LTV. Grow through content/SEO and university alliances.
  - Extend the P&L to 2033 so it shows the year we make money: 2030.
  - Incorporate as a S.A.P.I. de C.V., since an S.A.S. would pass its revenue cap in 2032 and funds cannot own its shares.
  - Do not build profile-based recommendations or buy/sell alerts (LMV art. 225).
