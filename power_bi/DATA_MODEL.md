# Power BI data model — NordicFlow CRM

The source repo ships no `.pbix`; it provides the DAX date script
(`dim_date.dax`) and the walkthrough in Module 5. This folder contains that
script, the reconstructed DAX measures, and the model documentation. The gold
tables are exported as CSV to `data/processed/powerbi/` for loading.

## Star schema

Dimensions: `gold__dim_accounts`, `gold__dim_users`, `gold__dim_geography`,
`dim_date` (calculated table in Power BI).

Facts: `gold__fact_deals`, `gold__fact_product_events`,
`gold__fact_product_events_daily` (aggregate used by the usage page),
`gold__fact_advanced_activation` (advanced table used directly).

| Relationship | Cardinality |
|---|---|
| fact_deals[AccountId] → dim_accounts[AccountId] | many-to-one |
| fact_product_events[AccountId] → dim_accounts[AccountId] | many-to-one |
| fact_product_events[UserId] → dim_users[UserId] | many-to-one |
| fact_product_events[CountryCode] → dim_geography[CountryCode] | many-to-one |
| dim_accounts[CountryCode] → dim_geography[CountryCode] | many-to-one |
| dim_date[Date] → fact_product_events[EventDate] | one-to-many |
| dim_date[Date] → fact_deals[CreatedDate] | one-to-many |
| dim_date[Date] → fact_advanced_activation[CreatedDate] | one-to-many |

## Report pages (Module 5)

1. **Executive Overview** — Total accounts, total product events, unique users,
   deals created; trends over time and the same KPIs split by market.
2. **Product Usage & Adoption** — Events, unique users, active accounts from
   events, events per active account; event-category and feature views.
3. **Activation & Time to Value** — Activated accounts, activation rate,
   average time-to-value; monthly activation and TTV trends.
4. **Activation Funnel & Health** — Active accounts (L14/L30), inactive
   accounts, activation rate and health monitoring by segment/market.

## Notes on activation

Two explicit definitions are kept in the gold table:

- `IsActivated` / `TimeToValueDays` — **strict**: both a deal-context core
  event and a deal within 14 days of signup.
- `IsActivatedDax` / `TimeToValueDax` — **relaxed** dashboard variant: either
  signal within 14 days is enough. The course adds this as a DAX calculated
  column because the strict flag was too aggressive; here it is computed in
  gold so the definition lives in one place.

`dim_date.dax` is the original date-table script from the course (3 years back,
1 year forward, ISO weeks, MTD/QTD/YTD flags).
