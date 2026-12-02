-- Setup: one row per return with the time of each step.
-- Run this before the numbered queries (run_sql.py does it for you).
--
-- scans has one row per scan. Here we turn it around ("pivot") so each
-- return becomes one row with four timestamps. MIN() picks the first scan
-- if a step was scanned twice. A step that was never scanned is NULL.
--
-- has_issue = 1 marks returns that sql/00_data_checks.sql flags.
-- The analysis queries (01-05) leave those out.

DROP VIEW IF EXISTS return_times;

CREATE VIEW return_times AS
WITH pivot AS (
    SELECT
        return_id,
        MIN(CASE WHEN step = 'received' THEN scanned_at END)                 AS received_at,
        MIN(CASE WHEN step = 'checked'  THEN scanned_at END)                 AS checked_at,
        MIN(CASE WHEN step = 'decided'  THEN scanned_at END)                 AS decided_at,
        MIN(CASE WHEN step = 'restocked_or_written_off' THEN scanned_at END) AS finished_at,
        COUNT(*) - COUNT(DISTINCT step)                                      AS extra_scans
    FROM scans
    GROUP BY return_id
)
SELECT
    p.return_id,
    r.product_id,
    r.merchant_id,
    r.reason,
    r.condition,
    r.outcome,
    pr.price,
    p.received_at,
    p.checked_at,
    p.decided_at,
    p.finished_at,
    CASE
        WHEN p.extra_scans > 0 THEN 1                                            -- duplicate scan
        WHEN p.received_at IS NULL                                     THEN 1    -- missing scan:
        WHEN p.checked_at  IS NULL AND p.decided_at  IS NOT NULL       THEN 1    -- a later step exists
        WHEN p.decided_at  IS NULL AND p.finished_at IS NOT NULL       THEN 1    -- but this one does not
        WHEN p.checked_at  < p.received_at                             THEN 1    -- out of order
        WHEN p.decided_at  < p.checked_at                              THEN 1
        WHEN p.finished_at < p.decided_at                              THEN 1
        ELSE 0
    END AS has_issue
FROM pivot p
JOIN returns  r  ON r.return_id   = p.return_id
JOIN products pr ON pr.product_id = r.product_id;
