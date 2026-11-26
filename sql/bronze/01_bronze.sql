-- ============================================================================
-- Module 2 - BRONZE LAYER
-- Landing zone: copy the source tables without applying business logic.
-- Geography is the exception: it arrives as an Excel file and is registered
-- as a temporary view by python/build_lakehouse.py before this script runs.
-- ============================================================================

CREATE OR REPLACE TABLE bronze__accounts AS SELECT * FROM raw__accounts;
CREATE OR REPLACE TABLE bronze__deals AS SELECT * FROM raw__deals;
CREATE OR REPLACE TABLE bronze__users AS SELECT * FROM raw__users;
CREATE OR REPLACE TABLE bronze__product_events AS SELECT * FROM raw__product_events;
CREATE OR REPLACE TABLE bronze__geography AS SELECT * FROM geo_source;
