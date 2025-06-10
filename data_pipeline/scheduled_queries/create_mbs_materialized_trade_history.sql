-- Author: Jesse Watson
-- Create Date: 2025-06-10
-- Last Editor: Jesse Watson
-- Last Edit Date: 2025-06-10
-- Description: This query runs after the 5:30 AM ET update to MBS reference data.  This query must run at 11:00 UTC because 5:30 AM is 10:30 AM UTC in Daylight Savings.
-- Schedule: Every day at 11:00 UTC

CREATE OR REPLACE TABLE
  mbs_auxiliary_views.mbs_materialized_trade_history AS
SELECT
  *
FROM
  mbs_auxiliary_views.trade_history_with_reference_data