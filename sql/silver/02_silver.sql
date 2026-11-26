-- ============================================================================
-- Module 2 - SILVER LAYER
-- Cleaning and augmentation: standardise text/casing and dates, fix known data
-- quality issues, join geography, derive recency/age buckets and flags.
-- All logic is anchored to a snapshot date = latest product event in the data,
-- so the synthetic 2026-2029 dates never produce negative "days since" values.
-- ============================================================================

-- 1. Geography: trim + upper country codes, de-duplicate FR, fill UK market ----
CREATE OR REPLACE TABLE silver__geography AS
WITH cleaned AS (
    SELECT DISTINCT
        UPPER(TRIM(country_code)) AS CountryCode,
        TRIM(country_name)        AS CountryName,
        TRIM(region)              AS Region,
        CASE
            WHEN UPPER(TRIM(country_code)) = 'UK'
             AND (market IS NULL OR TRIM(CAST(market AS VARCHAR)) = '')
            THEN 'UKI'
            ELSE TRIM(CAST(market AS VARCHAR))
        END                       AS Market,
        TRIM(currency)            AS Currency,
        TRIM(sales_region)        AS SalesRegion
    FROM bronze__geography
)
SELECT * FROM cleaned ORDER BY CountryCode;

-- 2. Accounts -----------------------------------------------------------------
CREATE OR REPLACE TABLE silver__accounts AS
WITH src AS (
    SELECT
        TRIM(account_id)                     AS AccountId,
        TRIM(account_name)                   AS AccountName,
        UPPER(TRIM(country_code))            AS CountryCode,
        TRIM(city)                           AS City,
        TRIM(industry)                       AS Industry,
        TRIM(employee_band)                  AS EmployeeBand,
        TRIM(segment)                        AS Segment,
        CAST(created_at AS TIMESTAMP)        AS CreatedAt,
        CAST(trial_start_date AS DATE)       AS TrialStartDate,
        CAST(trial_end_date AS DATE)         AS TrialEndDate,
        LOWER(TRIM(account_status))          AS AccountStatus,
        LOWER(TRIM(acquisition_channel))     AS AcquisitionChannel
    FROM bronze__accounts
),
snap AS (
    SELECT MAX(CAST(event_timestamp AS DATE)) AS SnapshotDate FROM bronze__product_events
)
SELECT
    s.AccountId,
    s.AccountName,
    s.CountryCode,
    s.City,
    s.Industry,
    s.EmployeeBand,
    s.Segment,
    s.CreatedAt,
    CAST(s.CreatedAt AS DATE) AS CreatedDate,
    s.TrialStartDate,
    s.TrialEndDate,
    s.AccountStatus,
    s.AcquisitionChannel,
    g.CountryName,
    g.Region,
    g.Market,
    g.SalesRegion,
    g.Currency,
    date_diff('day', CAST(s.CreatedAt AS DATE), snap.SnapshotDate) AS AccountAgeDays,
    CASE
        WHEN date_diff('day', CAST(s.CreatedAt AS DATE), snap.SnapshotDate) <= 90  THEN '0-90 days'
        WHEN date_diff('day', CAST(s.CreatedAt AS DATE), snap.SnapshotDate) <= 365 THEN '91-365 days'
        ELSE '1+ year'
    END AS AccountAgeBucket,
    CASE WHEN s.TrialStartDate IS NOT NULL AND s.TrialEndDate IS NOT NULL
         THEN date_diff('day', s.TrialStartDate, s.TrialEndDate) END AS TrialLengthDays,
    CASE WHEN s.TrialStartDate IS NOT NULL AND s.TrialEndDate IS NOT NULL
         THEN TRUE ELSE FALSE END AS HadTrial,
    CASE WHEN s.AccountStatus = 'active' THEN TRUE ELSE FALSE END AS IsActive
FROM src s
LEFT JOIN silver__geography g ON s.CountryCode = g.CountryCode
CROSS JOIN snap
ORDER BY s.AccountId;

-- 3. Deals --------------------------------------------------------------------
CREATE OR REPLACE TABLE silver__deals AS
WITH src AS (
    SELECT
        TRIM(deal_id)                        AS DealId,
        TRIM(account_id)                     AS AccountId,
        TRIM(owner_user_id)                  AS OwnerUserId,
        TRIM(pipeline_id)                    AS PipelineId,
        TRIM(current_stage_id)               AS CurrentStageId,
        LOWER(TRIM(status))                  AS Status,
        CAST(created_at AS TIMESTAMP)        AS CreatedAt,
        CAST(closed_at AS TIMESTAMP)         AS ClosedAt,
        CAST(last_stage_changed_at AS TIMESTAMP) AS LastStageChangedAt,
        amount                               AS Amount,
        TRIM(currency)                       AS Currency,
        UPPER(TRIM(country_code))            AS CountryCode,
        TRIM(source_system)                  AS SourceSystem
    FROM bronze__deals
),
snap AS (
    SELECT MAX(CAST(event_timestamp AS DATE)) AS SnapshotDate FROM bronze__product_events
)
SELECT
    s.*,
    CAST(s.CreatedAt AS DATE)  AS CreatedDate,
    CAST(s.ClosedAt AS DATE)   AS ClosedDate,
    CASE WHEN s.ClosedAt IS NOT NULL THEN TRUE ELSE FALSE END AS IsClosed,
    CASE WHEN s.Status = 'won' THEN TRUE ELSE FALSE END AS IsWon,
    CASE WHEN s.ClosedAt IS NOT NULL
         THEN date_diff('day', s.CreatedAt, s.ClosedAt) END AS DealCycleDays,
    date_diff('day', CAST(s.CreatedAt AS DATE), snap.SnapshotDate) AS DealAgeDays,
    TRY_CAST(regexp_extract(s.CurrentStageId, '[0-9]+') AS INTEGER) AS StageNumber
FROM src s
CROSS JOIN snap
ORDER BY s.DealId;

-- 4. Users --------------------------------------------------------------------
CREATE OR REPLACE TABLE silver__users AS
WITH src AS (
    SELECT
        TRIM(user_id)                        AS UserId,
        TRIM(account_id)                     AS AccountId,
        TRIM(full_name)                      AS FullName,
        TRIM(email)                          AS Email,
        LOWER(TRIM(job_role))                AS JobRole,
        LOWER(TRIM(user_status))             AS UserStatus,
        CAST(created_at AS TIMESTAMP)        AS CreatedAt,
        CAST(last_seen_at AS TIMESTAMP)      AS LastSeenAt,
        TRIM(timezone)                       AS Timezone,
        TRIM(locale)                         AS Locale,
        is_admin                             AS IsAdmin
    FROM bronze__users
),
snap AS (
    SELECT MAX(CAST(event_timestamp AS DATE)) AS SnapshotDate FROM bronze__product_events
)
SELECT
    s.*,
    CAST(s.CreatedAt AS DATE) AS CreatedDate,
    date_diff('day', CAST(s.LastSeenAt AS DATE), snap.SnapshotDate) AS DaysSinceLastSeen,
    CASE
        WHEN s.LastSeenAt IS NULL THEN 'Never seen'
        WHEN date_diff('day', CAST(s.LastSeenAt AS DATE), snap.SnapshotDate) <= 7  THEN 'Last 7 days'
        WHEN date_diff('day', CAST(s.LastSeenAt AS DATE), snap.SnapshotDate) <= 30 THEN '8-30 days'
        WHEN date_diff('day', CAST(s.LastSeenAt AS DATE), snap.SnapshotDate) <= 90 THEN '31-90 days'
        ELSE '90+ days'
    END AS RecencyBucket,
    CASE WHEN s.UserStatus = 'active' THEN TRUE ELSE FALSE END AS IsActiveUser
FROM src s
CROSS JOIN snap
ORDER BY s.UserId;

-- 5. Product events: remove test events, normalise names, derive category ------
CREATE OR REPLACE TABLE silver__product_events AS
WITH base AS (
    SELECT
        TRIM(event_id)                       AS EventId,
        TRIM(user_id)                        AS UserId,
        TRIM(account_id)                     AS AccountId,
        NULLIF(TRIM(deal_id), '')            AS DealId,
        LOWER(REPLACE(TRIM(event_name), ' ', '_')) AS EventNameRaw,
        CAST(event_timestamp AS TIMESTAMP)   AS EventTimestamp,
        COALESCE(CAST(event_date AS DATE), CAST(event_timestamp AS DATE)) AS EventDate,
        TRIM(platform)                       AS Platform,
        TRIM(device_type)                    AS DeviceType,
        TRIM(app_version)                    AS AppVersion,
        UPPER(TRIM(country_code))            AS CountryCode,
        COALESCE(event_properties, '')       AS EventProperties,
        COALESCE(is_test_event, FALSE)       AS IsTestEvent,
        TRIM(source_system)                  AS SourceSystem
    FROM bronze__product_events
    WHERE COALESCE(is_test_event, FALSE) = FALSE
),
enriched AS (
    SELECT
        * EXCLUDE (EventNameRaw),
        CASE
            WHEN EventNameRaw IN ('login', 'user_login') THEN 'login'
            WHEN EventNameRaw = 'viewdashboard' THEN 'view_dashboard'
            ELSE EventNameRaw
        END AS EventName,
        regexp_extract(EventProperties, '"feature_name"\s*:\s*"([^"]+)"', 1) AS FeatureName,
        CASE
            WHEN DealId IS NOT NULL
              OR regexp_extract(EventProperties, '"pipeline_id"', 0) <> ''
            THEN TRUE ELSE FALSE
        END AS HasDealContext,
        CASE
            WHEN EventName IN ('create_deal', 'move_deal_stage', 'log_activity', 'enable_automation')
                THEN 'Core Workflow'
            WHEN EventName IN ('login', 'view_dashboard') THEN 'Access & Discovery'
            WHEN EventName = 'invite_user' THEN 'Collaboration'
            ELSE 'Other'
        END AS EventCategory
    FROM base
)
SELECT * FROM enriched ORDER BY EventTimestamp;
