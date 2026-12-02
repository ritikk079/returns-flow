-- 02 Time between steps
-- Question: how long does each step take, for a normal return and a slow one?
--
-- Median = the middle return. P90 = 9 out of 10 returns are faster than this.
-- We use P90 because averages hide the slow tail that causes backlog.
--
-- Method (nearest rank): sort the hours within each stage with ROW_NUMBER,
-- then take the first row at or past 50% (median) and 90% (P90).
-- Only clean, finished steps are used.

WITH durations AS (
    SELECT 1 AS stage_order, 'received -> checked' AS stage,
           (julianday(checked_at) - julianday(received_at)) * 24 AS hours
    FROM return_times WHERE has_issue = 0 AND checked_at IS NOT NULL
    UNION ALL
    SELECT 2, 'checked -> decided',
           (julianday(decided_at) - julianday(checked_at)) * 24
    FROM return_times WHERE has_issue = 0 AND decided_at IS NOT NULL
    UNION ALL
    SELECT 3, 'decided -> restocked / written off',
           (julianday(finished_at) - julianday(decided_at)) * 24
    FROM return_times WHERE has_issue = 0 AND finished_at IS NOT NULL
    UNION ALL
    SELECT 4, 'total: received -> done',
           (julianday(finished_at) - julianday(received_at)) * 24
    FROM return_times WHERE has_issue = 0 AND finished_at IS NOT NULL
),
ranked AS (
    SELECT stage_order, stage, hours,
           ROW_NUMBER() OVER (PARTITION BY stage ORDER BY hours) AS rn,
           COUNT(*)     OVER (PARTITION BY stage)                AS n
    FROM durations
)
SELECT stage,
       n                                                     AS returns,
       ROUND(MIN(CASE WHEN rn >= 0.5 * n THEN hours END), 1) AS median_hours,
       ROUND(MIN(CASE WHEN rn >= 0.9 * n THEN hours END), 1) AS p90_hours,
       ROUND(MIN(CASE WHEN rn >= 0.5 * n THEN hours END) / 24, 1) AS median_days,
       ROUND(MIN(CASE WHEN rn >= 0.9 * n THEN hours END) / 24, 1) AS p90_days
FROM ranked
GROUP BY stage_order, stage, n
ORDER BY stage_order;
