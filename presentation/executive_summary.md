# NordicFlow CRM — Product Analytics Executive Summary

**Case:** a European B2B SaaS CRM company with strong signup growth but inconsistent
activation, surface-level usage being mistaken for engagement, early churn among
smaller customers, and conflicting dashboards across teams.

**Interview introduction (from Module 5):** *"This project is an end-to-end product
analytics case focused on understanding customer usage, activation and time-to-value
for a SaaS product. The goal was to design an analytical model and dashboards that
product and growth teams could use to monitor performance, identify bottlenecks and
decide where to make a change."*

## What was built

1. **Business framing** — stakeholders (Product Management, Sales Leadership) and
   their questions were mapped to KPIs before any data was touched.
2. **Lakehouse** — `raw → bronze → silver → gold` in DuckDB: 4 source tables plus
   an Excel geography file, standardised and quality-checked in silver, then a
   Kimball-style gold model with 3 dimensions, 2 atomic facts, 1 daily aggregate
   and 1 advanced activation table.
3. **Activation logic** — an explainable signal combining core product usage and
   deal creation within 14 days of signup, with a relaxed dashboard variant.
4. **Decision-ready views** — four report pages (Executive Overview, Product
   Usage & Adoption, Activation & Time-to-Value, Activation Funnel & Health) in
   the Streamlit frontend, with matching Power BI DAX measures.

## Headline numbers (current data snapshot)

| Metric | Value |
|---|---:|
| Accounts | 120 |
| Product events (test events removed) | 60,552 |
| Users | 400 |
| Deals | 6,443 (17.7% won) |
| Active accounts (last 14 days) | 50 |
| Strictly activated accounts | 21 (17.5%), avg 9.9 days to value |
| Dashboard-activated accounts (relaxed) | 89, avg 7.1 days to value |
| Top event categories | Core Workflow 48,450; Access & Discovery 8,105; Collaboration 3,997 |

## Insights and decisions

- **Activity is not value.** Most events are workflow events, but only ~18% of
  accounts reach the strict activation definition. Login/view events alone must
  not be reported as engagement success.
- **Time-to-value is short once it happens.** Activated accounts reach value in
  roughly one week, so the bottleneck is *starting* meaningful usage, not the
  speed after the first signal.
- **Deal progression is a lever.** 70% of deals remain open; combining deal
  signals with product usage gives a clearer picture of pipeline health than
  either source alone.
- **Market segmentation matters.** Nordic accounts are half the base; activation
  and health should be tracked by market and segment, not only globally.

**Recommended actions:** focus onboarding on the first 14 days, promote core
workflow features (pipeline, deal, automation) early, follow up with accounts
that are active but not activated, and use the health page to prioritise
at-risk accounts by market.

## Portfolio framing (Business → Data → Insight → Decision)

Business question → KPI definition → dimension/fact design → activation logic →
dashboard → insight → recommended action. Lead with the problem and the decision
it supports; use the SQL, DAX and lakehouse layers as evidence of how the answer
was made trustworthy.
