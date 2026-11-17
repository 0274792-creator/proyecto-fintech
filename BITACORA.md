# BITACORA

## Entry 2026-08-27
- Goal: Build a defensible unit-economics model for the Wealthtech project.
- What the AI did: Reviewed the repository, identified the closest FinTech vertical, analyzed comparable pricing, constructed a bottom-up acquisition funnel and calculated CAC, ARPU, contribution margin, churn-based lifetime, LTV, LTV/CAC and payback.
- What I decided: Use a subscription-based base case of MXN 600/month, with the approved project assumptions and explicitly classify AUM metrics as not applicable because the platform does not manage or custody client assets.

## Entry 2026-08-27 - Presentation progress alignment
- Goal: Prepare presentation progress and align the presentation with the current project implementation and approved unit economics.
- What AI did: Organized the existing project information into a presentation structure, checked consistency with the repository, and separated implemented functionality, financial assumptions and calculated values.
- What I decided: Present the project as a Wealthtech investment analytics platform, keep the approved base-case unit economics, and clearly distinguish current implementation from future functionality.

## Approved base-case unit economics
- CAC = MXN 3,000
- ARPU = MXN 600/month
- Gross Margin = 72%
- Contribution Margin = MXN 432/month
- Monthly Churn = 4%
- Customer Lifetime = 25 months
- LTV = MXN 10,800
- LTV/CAC = 3.6x
- CAC Payback = 6.9 months
- AUM = N/A
- Fee on AUM = N/A
- Assets per user = N/A

## Entry 2026-08-27 - Documentation and evidence strengthening
- Goal: Strengthen technical documentation, prototype evidence, metric defense and presentation depth.
- What AI did: Audited and documented actual repository functionality, technical architecture, data pipeline, prototype evidence and financial metric explanations.
- What I decided: Keep the project positioned as a Wealthtech analytics/data prototype, preserve the approved financial model, and clearly distinguish implemented functionality from planned functionality.

## Entry 2026-10-27 - First functional MVP interface
- Goal: Replace the disliked visual mockup with a black interface, white outlines, a prominent animated logo, and real market-data CSV export.
- What AI did: Added a local Python web app with asset/date filters, Yahoo Finance queries, a real-data table and closing-price chart, and filtered CSV download. Added query-validation and data-normalization tests; verified a live GLD data query returned 21 rows for September 2026.
- What I decided: Keep the Wealthtech market-data scope and make the visual direction black with white borders and an animated brand mark. This is a local MVP, not a production or real-time investing product.
- Next product decisions: Review the dashboard appearance; decide whether the first release should retain CSV only or add Excel; decide which configured assets should be selected by default.
