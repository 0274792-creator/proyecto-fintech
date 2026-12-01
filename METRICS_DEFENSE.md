# METRICS_DEFENSE.md

> **Superseded on 30 Nov 2026.** The figures in this file are the August 2026 version (ARPU MXN 600, churn 4%, CAC MXN 3,000). The current numbers come from `modelo/MarketLens_Modelo_Financiero.xlsx`, summarized in AGENTS.md, LEGAL.md and PROBLEM_VALIDATION.md.


## CAC
- Definition: Customer acquisition cost; the cost to acquire one paying customer.
- Formula: Monthly ad spend ÷ paying customers
- Our number: MXN 3,000
- Where our number comes from: Project funnel assumption: MXN 60,000 monthly spend ÷ 20 paying customers
- Assumption or calculation: Calculation derived from assumptions
- Likely professor question: Why is CAC not just an arbitrary number?
- Short answer: Because it is calculated from a bottom-up funnel using project assumptions: MXN 60,000 ad spend, 3,333 clicks, 100 signups, 20 paying customers.

## ARPU
- Definition: Average revenue per user per month.
- Formula: Monthly revenue per customer
- Our number: MXN 600/month
- Where our number comes from: Project pricing assumption informed by comparable subscription products such as TradingView Plus, Koyfin Plus, and Finviz Elite
- Assumption or calculation: Assumption
- Likely professor question: Why is ARPU not an external benchmark?
- Short answer: It is a project pricing assumption, while the comparable prices are used only to inform the pricing band.

## Gross Margin
- Definition: Share of revenue remaining after direct variable costs.
- Formula: Gross Margin = 72%
- Our number: 72%
- Where our number comes from: Approved project assumption
- Assumption or calculation: Assumption
- Likely professor question: Why is your gross margin not 100%?
- Short answer: Because the model includes realistic direct costs such as data, hosting, and support-related variable costs.

## Contribution Margin
- Definition: Revenue left after variable costs to cover fixed expenses and generate profit.
- Formula: ARPU × Gross Margin
- Our number: MXN 432/month
- Where our number comes from: MXN 600/month × 72%
- Assumption or calculation: Calculation using project assumptions
- Likely professor question: Why use contribution margin instead of simple ARPU?
- Short answer: Contribution margin reflects the actual economic value after variable costs, which is the correct basis for customer lifetime and LTV.

## Monthly Churn
- Definition: Percentage of customers lost each month.
- Formula: Monthly customer loss rate
- Our number: 4%
- Where our number comes from: Approved project assumption
- Assumption or calculation: Assumption
- Likely professor question: Why is churn not lower?
- Short answer: The model assumes a moderate monthly churn rate for a new digital subscription product without strong switching costs.

## Customer Lifetime
- Definition: Average months a customer remains active.
- Formula: 1 ÷ Monthly Churn
- Our number: 25 months
- Where our number comes from: 1 ÷ 4%
- Assumption or calculation: Calculation from churn assumption
- Likely professor question: How do you get 25 months?
- Short answer: A 4% monthly churn rate implies an average customer lifespan of about 25 months.

## LTV
- Definition: Lifetime value of one customer.
- Formula: Contribution Margin × Customer Lifetime
- Our number: MXN 10,800
- Where our number comes from: MXN 432/month × 25 months
- Assumption or calculation: Calculation from assumptions
- Likely professor question: Why is LTV based on contribution margin and not ARPU?
- Short answer: Because LTV should reflect what remains after direct variable costs, not just headline revenue.

## LTV/CAC
- Definition: Efficiency ratio showing how much lifetime value is created per unit of customer acquisition cost.
- Formula: LTV ÷ CAC
- Our number: 3.6x
- Where our number comes from: MXN 10,800 ÷ MXN 3,000
- Assumption or calculation: Calculation from approved values
- Likely professor question: Is 3.6x good?
- Short answer: It indicates that modeled lifetime contribution exceeds modeled acquisition cost by 3.6 times; it is a model result, not an industry benchmark.

## CAC Payback
- Definition: Number of months needed to recover CAC from contribution margin.
- Formula: CAC ÷ Contribution Margin
- Our number: 6.9 months
- Where our number comes from: MXN 3,000 ÷ MXN 432/month
- Assumption or calculation: Calculation from CAC and contribution margin
- Likely professor question: Why is the payback period around 7 months?
- Short answer: Because the acquisition cost is recovered by about MXN 432 per month in contribution margin, so the recovery period is just under 7 months.

## AUM / Wealthtech metrics
- Definition: Assets under management and related wealth-management metrics.
- Formula: Not applicable
- Our number: N/A
- Where our number comes from: The project does not manage or custody client assets
- Assumption or calculation: Not applicable
- Likely professor question: Why are AUM metrics not included?
- Short answer: Because this product provides investment analytics and market data rather than managing client portfolios or holding assets on behalf of users.

## Summary
The approved base-case model is built from a disciplined funnel and clear separation between assumptions and calculated values. The key operating result is: CAC = MXN 3,000, ARPU = MXN 600/month, contribution margin = MXN 432/month, customer lifetime = 25 months, LTV = MXN 10,800, LTV/CAC = 3.6x, and CAC payback = 6.9 months.

## Expanded Metric Defense

The sections below use the same structure for each metric: definition, formula, inputs, substitution, result, interpretation, relevance, classification, justification, risk, likely question, and oral answer.

### CAC
- DEFINITION: Cost to acquire one paying customer.
- FORMULA: Monthly advertising spend / new paying customers.
- OUR INPUTS: MXN 60,000 spend; 20 paying customers.
- SUBSTITUTION: MXN 60,000 / 20.
- RESULT: MXN 3,000.
- INTERPRETATION: The modeled acquisition cost per new paying customer is MXN 3,000.
- WHY IT MATTERS: It determines how much contribution is needed before acquisition investment is recovered.
- CLASSIFICATION: Calculated value.
- JUSTIFICATION: Derived from the project acquisition funnel, not presented as a sourced benchmark.
- RISK / SENSITIVITY: Higher CPC or lower conversion reduces customers and increases CAC.
- LIKELY PROFESSOR QUESTION: Why is CAC calculated instead of assumed?
- ORAL DEFENSE ANSWER: It is calculated from MXN 60,000 spend divided by 20 modeled paying customers.

### ARPU
- DEFINITION: Average monthly revenue per user or paying customer.
- FORMULA: Monthly subscription price per customer.
- OUR INPUTS: MXN 600/month.
- SUBSTITUTION: Monthly price = MXN 600.
- RESULT: MXN 600/month.
- INTERPRETATION: The model assumes one paying customer produces MXN 600 in monthly revenue.
- WHY IT MATTERS: It drives contribution margin, LTV, and payback.
- CLASSIFICATION: Project assumption.
- JUSTIFICATION: Informed by approved public comparable prices; MXN 600 is not itself an external benchmark.
- RISK / SENSITIVITY: A lower price reduces contribution margin and LTV and lengthens payback.
- LIKELY PROFESSOR QUESTION: Is MXN 600 a market fact?
- ORAL DEFENSE ANSWER: No. It is our pricing assumption informed by comparable analytics subscriptions.

### Gross Margin
- DEFINITION: Revenue remaining after direct variable costs, expressed as a percentage of revenue.
- FORMULA: Revenue remaining after direct variable costs / revenue.
- OUR INPUTS: 72% approved project assumption.
- SUBSTITUTION: Gross Margin = 72%.
- RESULT: 72%.
- INTERPRETATION: The model retains 72% of subscription revenue after modeled direct variable costs.
- WHY IT MATTERS: It determines the contribution available to recover CAC and cover fixed costs.
- CLASSIFICATION: Project assumption.
- JUSTIFICATION: The model recognizes direct costs such as data, hosting, payment processing, and support; no external benchmark is claimed.
- RISK / SENSITIVITY: Lower margin lowers contribution margin and LTV and lengthens payback.
- LIKELY PROFESSOR QUESTION: Why is gross margin not 100%?
- ORAL DEFENSE ANSWER: Because the model allows for direct variable operating costs.

### Contribution Margin
- DEFINITION: Monthly revenue remaining after variable costs.
- FORMULA: ARPU × Gross Margin.
- OUR INPUTS: MXN 600/month; 72%.
- SUBSTITUTION: MXN 600 × 0.72.
- RESULT: MXN 432/month.
- INTERPRETATION: Each modeled customer contributes MXN 432 per month before fixed costs.
- WHY IT MATTERS: It is the cash contribution used for LTV and CAC payback.
- CLASSIFICATION: Calculated value.
- JUSTIFICATION: Calculated directly from approved ARPU and gross margin.
- RISK / SENSITIVITY: Lower ARPU or margin reduces this amount.
- LIKELY PROFESSOR QUESTION: Why not use ARPU for LTV?
- ORAL DEFENSE ANSWER: Contribution margin avoids overstating value by accounting for variable costs.

### Monthly Churn
- DEFINITION: Percentage of customers lost during a month.
- FORMULA: Monthly customer loss rate.
- OUR INPUTS: 4% approved project assumption.
- SUBSTITUTION: Monthly churn = 4%.
- RESULT: 4%.
- INTERPRETATION: The model assumes 4 of every 100 customers are lost per month as an average rate.
- WHY IT MATTERS: Churn determines customer lifetime and therefore LTV.
- CLASSIFICATION: Project assumption.
- JUSTIFICATION: A planning assumption for a new subscription product; no external benchmark is claimed.
- RISK / SENSITIVITY: Higher churn shortens lifetime and lowers LTV and LTV/CAC.
- LIKELY PROFESSOR QUESTION: What if churn is worse?
- ORAL DEFENSE ANSWER: Lifetime and LTV fall because lifetime is calculated as 1 divided by churn.

### Customer Lifetime
- DEFINITION: Modeled average number of active months per customer.
- FORMULA: 1 / Monthly Churn.
- OUR INPUTS: 4% churn.
- SUBSTITUTION: 1 / 0.04.
- RESULT: 25 months.
- INTERPRETATION: The churn assumption implies a 25-month average lifetime.
- WHY IT MATTERS: It estimates how long contribution margin can accumulate.
- CLASSIFICATION: Calculated value.
- JUSTIFICATION: Derived from the approved churn assumption.
- RISK / SENSITIVITY: Higher churn reduces lifetime; lower churn increases it.
- LIKELY PROFESSOR QUESTION: How do you get 25 months?
- ORAL DEFENSE ANSWER: One divided by 4% equals 25 months.

### LTV
- DEFINITION: Modeled contribution value generated by one customer over the customer lifetime.
- FORMULA: Contribution Margin × Customer Lifetime.
- OUR INPUTS: MXN 432/month; 25 months.
- SUBSTITUTION: MXN 432 × 25.
- RESULT: MXN 10,800.
- INTERPRETATION: One modeled customer produces MXN 10,800 in cumulative contribution over the assumed lifetime.
- WHY IT MATTERS: It compares customer value with CAC.
- CLASSIFICATION: Calculated value.
- JUSTIFICATION: Uses contribution margin, not revenue, and the approved lifetime.
- RISK / SENSITIVITY: Lower margin or higher churn reduces LTV.
- LIKELY PROFESSOR QUESTION: Why is LTV not MXN 15,000?
- ORAL DEFENSE ANSWER: Because LTV uses MXN 432 contribution per month, not the full MXN 600 revenue.

### LTV/CAC
- DEFINITION: Modeled lifetime contribution divided by acquisition cost.
- FORMULA: LTV / CAC.
- OUR INPUTS: MXN 10,800 LTV; MXN 3,000 CAC.
- SUBSTITUTION: MXN 10,800 / MXN 3,000.
- RESULT: 3.6x.
- INTERPRETATION: Modeled lifetime contribution is 3.6 times modeled acquisition cost.
- WHY IT MATTERS: It summarizes the relationship between acquisition investment and customer value.
- CLASSIFICATION: Calculated value.
- JUSTIFICATION: Derived only from the approved LTV and CAC.
- RISK / SENSITIVITY: Higher CAC or lower LTV reduces the ratio.
- LIKELY PROFESSOR QUESTION: Is 3.6x an industry benchmark?
- ORAL DEFENSE ANSWER: No. It is our calculated base-case result.

### CAC Payback
- DEFINITION: Modeled months needed to recover CAC through monthly contribution margin.
- FORMULA: CAC / Contribution Margin.
- OUR INPUTS: MXN 3,000 CAC; MXN 432/month contribution margin.
- SUBSTITUTION: MXN 3,000 / MXN 432 = 6.944...
- RESULT: 6.9 months rounded to one decimal.
- INTERPRETATION: The model recovers acquisition cost in just under seven contribution months.
- WHY IT MATTERS: It indicates the time capital remains tied up after acquisition.
- CLASSIFICATION: Calculated value.
- JUSTIFICATION: Derived from approved CAC and contribution margin.
- RISK / SENSITIVITY: Higher CAC or lower margin lengthens payback.
- LIKELY PROFESSOR QUESTION: Why is the result 6.9 rather than 7?
- ORAL DEFENSE ANSWER: The unrounded result is 6.944 months, reported as 6.9 to one decimal.

### AUM
- DEFINITION: Assets under management held or managed for customers.
- FORMULA: Not applicable to this product.
- OUR INPUTS: No managed or custodied customer assets.
- SUBSTITUTION: AUM = N/A.
- RESULT: N/A.
- INTERPRETATION: The repository does not manage customer portfolios or assets.
- WHY IT MATTERS: It distinguishes this analytics product from an asset manager or custodian.
- CLASSIFICATION: Not applicable.
- JUSTIFICATION: The product retrieves and exports market data only.
- RISK / SENSITIVITY: No AUM sensitivity applies while asset management is out of scope.
- LIKELY PROFESSOR QUESTION: Why do you not report AUM?
- ORAL DEFENSE ANSWER: The platform does not manage or custody client assets, so there is no project AUM.

### Fee on AUM
- DEFINITION: Revenue charged as a fee on assets managed.
- FORMULA: Not applicable to this product.
- OUR INPUTS: No managed assets and no AUM fee mechanism.
- SUBSTITUTION: Fee on AUM = N/A.
- RESULT: N/A.
- INTERPRETATION: The modeled subscription is not a management fee on client assets.
- WHY IT MATTERS: It clarifies that monetization is subscription-based rather than AUM-based.
- CLASSIFICATION: Not applicable.
- JUSTIFICATION: Custody, portfolio management, and asset-based billing are out of scope.
- RISK / SENSITIVITY: No AUM-fee sensitivity applies to the current model.
- LIKELY PROFESSOR QUESTION: Is the MXN 600 fee charged on assets?
- ORAL DEFENSE ANSWER: No. MXN 600/month is the modeled subscription price, not a fee on AUM.

### Assets per user
- DEFINITION: Customer assets managed or held per user.
- FORMULA: Managed assets / users with managed assets.
- OUR INPUTS: No managed customer assets.
- SUBSTITUTION: Assets per user = N/A.
- RESULT: N/A.
- INTERPRETATION: Users receive data outputs; they do not place assets into this product.
- WHY IT MATTERS: It prevents applying custody or portfolio metrics to an analytics workflow.
- CLASSIFICATION: Not applicable.
- JUSTIFICATION: No asset accounts or portfolio management exist in the repository.
- RISK / SENSITIVITY: No asset-per-user sensitivity applies.
- LIKELY PROFESSOR QUESTION: What assets does each user hold in the platform?
- ORAL DEFENSE ANSWER: None are held in the platform; the product only prepares market data.

## ASSUMPTION DEFENSE

### Monthly advertising spend — MXN 60,000
- Meaning: Monthly acquisition budget in the model.
- Selection: A defined planning budget for the base case.
- Status: Project assumption; not source-backed.
- If worse: Lower spend may produce fewer clicks and paying customers; the funnel changes and CAC may not remain MXN 3,000.
- Downstream metrics: Paying customers and CAC are directly affected; LTV does not change unless customer mix or pricing changes.

### CPC — MXN 18
- Meaning: Modeled cost per paid click.
- Selection: A project traffic-cost assumption.
- Status: Project assumption; not presented as an industry benchmark.
- If worse: Higher CPC produces fewer than approximately 3,333 clicks for the same spend.
- Downstream metrics: Signups, paying customers, and CAC worsen.

### Landing-page conversion — 3%
- Meaning: Share of clicks that become signups.
- Selection: A project funnel assumption.
- Status: Project assumption; no external benchmark claimed.
- If worse: Fewer clicks become signups.
- Downstream metrics: Signups, paying customers, and CAC worsen.

### Signup-to-paid conversion — 20%
- Meaning: Share of signups that become paying customers.
- Selection: A project funnel assumption.
- Status: Project assumption; no external benchmark claimed.
- If worse: Fewer paying customers result from approximately 100 signups.
- Downstream metrics: Paying customers and CAC worsen.

### ARPU / price — MXN 600/month
- Meaning: Modeled monthly subscription price per paying customer.
- Selection: Informed by approved comparable pricing from TradingView Plus, Koyfin Plus, and Finviz Elite.
- Status: Project assumption, not an external benchmark.
- If worse: Lower price reduces contribution margin and LTV and lengthens payback.
- Downstream metrics: Contribution Margin, LTV, LTV/CAC, and CAC Payback change.

### Gross Margin — 72%
- Meaning: Share of revenue remaining after direct variable costs.
- Selection: Approved planning assumption that recognizes data, hosting, payment, and support-related costs.
- Status: Project assumption; no external benchmark claimed.
- If worse: Contribution margin declines.
- Downstream metrics: Contribution Margin, LTV, LTV/CAC, and CAC Payback change.

### Monthly Churn — 4%
- Meaning: Modeled share of customers lost each month.
- Selection: Approved planning assumption for the subscription base case.
- Status: Project assumption; no external benchmark claimed.
- If worse: Customer lifetime falls below 25 months.
- Downstream metrics: Customer Lifetime, LTV, and LTV/CAC worsen; payback itself is based on CAC and contribution margin.
