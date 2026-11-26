-- ============================================================================
-- Module 3 - GOLD LAYER
-- Business-ready star schema: three dimensions, two atomic facts, one daily
-- aggregate and one advanced activation table.
-- ============================================================================

-- Dimensions ------------------------------------------------------------------
CREATE OR REPLACE TABLE gold__dim_accounts AS
SELECT
    AccountId, AccountName, CountryCode, City, Industry, EmployeeBand, Segment,
    CreatedDate, TrialStartDate, TrialEndDate, AccountStatus, AcquisitionChannel,
    CountryName, Region, Market, SalesRegion, Currency,
    AccountAgeDays, AccountAgeBucket, TrialLengthDays, HadTrial, IsActive
FROM silver__accounts ORDER BY AccountId;

CREATE OR REPLACE TABLE gold__dim_users AS
SELECT
    UserId, AccountId, FullName, Email, JobRole, UserStatus, CreatedDate,
    LastSeenAt, Timezone, Locale, IsAdmin, RecencyBucket, IsActiveUser
FROM silver__users ORDER BY UserId;

CREATE OR REPLACE TABLE gold__dim_geography AS
SELECT CountryCode, CountryName, Region, Market, SalesRegion, Currency
FROM silver__geography ORDER BY CountryCode;

-- Facts -----------------------------------------------------------------------
CREATE OR REPLACE TABLE gold__fact_deals AS
SELECT
    DealId, AccountId, OwnerUserId, PipelineId, CurrentStageId, Status,
    CreatedDate, ClosedDate, LastStageChangedAt, Amount, Currency, CountryCode,
    SourceSystem, IsClosed, IsWon, DealCycleDays, DealAgeDays, StageNumber
FROM silver__deals ORDER BY DealId;

CREATE OR REPLACE TABLE gold__fact_product_events AS
SELECT
    EventId, UserId, AccountId, DealId, EventDate, EventTimestamp, EventName,
    EventCategory, FeatureName, HasDealContext, Platform, DeviceType, AppVersion,
    CountryCode, SourceSystem
FROM silver__product_events ORDER BY EventTimestamp;

-- Daily aggregate used by the Power BI product-usage page ----------------------
CREATE OR REPLACE TABLE gold__fact_product_events_daily AS
SELECT
    EventDate,
    CountryCode,
    EventCategory,
    COUNT(*) AS EventCount,
    COUNT(DISTINCT UserId) AS UniqueUsers,
    COUNT(DISTINCT AccountId) AS ActiveAccounts
FROM silver__product_events
GROUP BY EventDate, CountryCode, EventCategory
ORDER BY EventDate, CountryCode, EventCategory;

-- Advanced analytics: activation and time-to-value -----------------------------
-- Strict activation: both a core workflow event AND a deal within 14 days.
-- Relaxed ("DAX") variant used in the dashboards: either signal is enough.
CREATE OR REPLACE TABLE gold__fact_advanced_activation AS
WITH accounts AS (
    SELECT AccountId, CAST(CreatedDate AS DATE) AS CreatedDate
    FROM gold__dim_accounts
),
core_events AS (
    SELECT e.AccountId,
           MIN(CAST(e.EventDate AS DATE)) AS FirstCoreEventDate,
           COUNT(*) AS CoreEventsInFirst14Days
    FROM gold__fact_product_events e
    JOIN accounts a ON e.AccountId = a.AccountId
    WHERE e.HasDealContext = TRUE
      AND CAST(e.EventDate AS DATE) BETWEEN a.CreatedDate AND a.CreatedDate + INTERVAL 14 DAY
    GROUP BY 1
),
deals AS (
    SELECT d.AccountId,
           MIN(CAST(d.CreatedDate AS DATE)) AS FirstDealDate,
           COUNT(*) AS DealsInFirst14Days
    FROM gold__fact_deals d
    JOIN accounts a ON d.AccountId = a.AccountId
    WHERE CAST(d.CreatedDate AS DATE) BETWEEN a.CreatedDate AND a.CreatedDate + INTERVAL 14 DAY
    GROUP BY 1
),
any_core AS (
    SELECT e.AccountId, MIN(CAST(e.EventDate AS DATE)) AS FirstAnyCoreDate
    FROM gold__fact_product_events e
    JOIN accounts a ON e.AccountId = a.AccountId
    WHERE e.EventCategory = 'Core Workflow'
      AND CAST(e.EventDate AS DATE) BETWEEN a.CreatedDate AND a.CreatedDate + INTERVAL 14 DAY
    GROUP BY 1
)
SELECT
    a.AccountId,
    a.CreatedDate,
    e.FirstCoreEventDate,
    d.FirstDealDate,
    ac.FirstAnyCoreDate,
    CASE WHEN e.FirstCoreEventDate IS NOT NULL AND d.FirstDealDate IS NOT NULL
         THEN GREATEST(e.FirstCoreEventDate, d.FirstDealDate) END AS ActivationDate,
    CASE WHEN e.FirstCoreEventDate IS NOT NULL AND d.FirstDealDate IS NOT NULL
         THEN TRUE ELSE FALSE END AS IsActivated,
    CASE WHEN e.FirstCoreEventDate IS NOT NULL AND d.FirstDealDate IS NOT NULL
         THEN date_diff('day', a.CreatedDate, GREATEST(e.FirstCoreEventDate, d.FirstDealDate)) END AS TimeToValueDays,
    COALESCE(e.CoreEventsInFirst14Days, 0) AS CoreEventsInFirst14Days,
    COALESCE(d.DealsInFirst14Days, 0)      AS DealsInFirst14Days,
    -- Relaxed variant: either a core workflow event or any deal in 14 days
    COALESCE(ac.FirstAnyCoreDate IS NOT NULL OR d.FirstDealDate IS NOT NULL, FALSE) AS IsActivatedDax,
    CASE WHEN ac.FirstAnyCoreDate IS NOT NULL OR d.FirstDealDate IS NOT NULL
         THEN date_diff('day', a.CreatedDate,
                        GREATEST(COALESCE(ac.FirstAnyCoreDate, d.FirstDealDate),
                                 COALESCE(d.FirstDealDate, ac.FirstAnyCoreDate))) END AS TimeToValueDax
FROM accounts a
LEFT JOIN core_events e ON a.AccountId = e.AccountId
LEFT JOIN deals d ON a.AccountId = d.AccountId
LEFT JOIN any_core ac ON a.AccountId = ac.AccountId
ORDER BY a.AccountId;
