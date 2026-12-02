-- 05 Top causes of delay
-- Question: what makes a return slow?
--
-- "Slow" = total time (received -> restocked / written off) in the slowest 10%,
-- i.e. above the P90 from 02. We find that cut-off with the same
-- ROW_NUMBER / COUNT trick, so nothing is hard-coded.
--
-- For each possible cause we compare two shares:
--   share_of_slow_pct  how much of the SLOW returns have this value
--   share_of_all_pct   how much of ALL finished returns have this value
-- ratio = share_of_slow / share_of_all.
--   ratio 1   -> this value is just as common among slow returns as overall (no effect)
--   ratio 3   -> this value shows up 3x more often among slow returns (likely cause)
-- Only values with at least 30 returns are shown, so tiny groups don't mislead.
-- Clean, finished returns only.

-- 05a: which merchants, reasons, conditions and arrival weeks are over-represented among slow returns
WITH finished AS (
    SELECT rt.*,
           (julianday(finished_at) - julianday(received_at)) * 24 AS total_hours,
           m.merchant_name,
           DATE(received_at, '-6 days', 'weekday 1')  AS arrival_week   -- the Monday on or before arrival
    FROM return_times rt
    JOIN merchants m ON m.merchant_id = rt.merchant_id
    WHERE rt.has_issue = 0 AND rt.finished_at IS NOT NULL
),
ranked AS (
    SELECT total_hours,
           ROW_NUMBER() OVER (ORDER BY total_hours) AS rn,
           COUNT(*)     OVER ()                     AS n
    FROM finished
),
cutoff AS (
    SELECT MIN(total_hours) AS p90_hours FROM ranked WHERE rn >= 0.9 * n
),
flagged AS (
    SELECT f.*, CASE WHEN f.total_hours > c.p90_hours THEN 1 ELSE 0 END AS is_slow
    FROM finished f CROSS JOIN cutoff c
),
causes AS (
    SELECT 'merchant'     AS cause_type, merchant_name AS cause_value, is_slow FROM flagged
    UNION ALL
    SELECT 'reason',       reason,        is_slow FROM flagged
    UNION ALL
    SELECT 'condition',    condition,     is_slow FROM flagged
    UNION ALL
    SELECT 'arrival_week', arrival_week,  is_slow FROM flagged
),
totals AS (
    SELECT COUNT(*) AS all_n, SUM(is_slow) AS slow_n FROM flagged
)
SELECT c.cause_type,
       c.cause_value,
       COUNT(*)                                                 AS returns,
       SUM(c.is_slow)                                           AS slow_returns,
       ROUND(100.0 * SUM(c.is_slow) / t.slow_n, 1)              AS share_of_slow_pct,
       ROUND(100.0 * COUNT(*) / t.all_n, 1)                     AS share_of_all_pct,
       ROUND((1.0 * SUM(c.is_slow) / t.slow_n) / (1.0 * COUNT(*) / t.all_n), 2) AS ratio
FROM causes c CROSS JOIN totals t
GROUP BY c.cause_type, c.cause_value
HAVING COUNT(*) >= 30
ORDER BY ratio DESC
LIMIT 15;

-- 05b: where does the time go? Median hours per step, slow returns vs the rest
WITH finished AS (
    SELECT (julianday(checked_at)  - julianday(received_at)) * 24 AS wait_check,
           (julianday(decided_at)  - julianday(checked_at))  * 24 AS wait_decision,
           (julianday(finished_at) - julianday(decided_at))  * 24 AS wait_restock,
           (julianday(finished_at) - julianday(received_at)) * 24 AS total_hours
    FROM return_times
    WHERE has_issue = 0 AND finished_at IS NOT NULL
),
ranked AS (
    SELECT total_hours, ROW_NUMBER() OVER (ORDER BY total_hours) AS rn, COUNT(*) OVER () AS n
    FROM finished
),
cutoff AS (
    SELECT MIN(total_hours) AS p90_hours FROM ranked WHERE rn >= 0.9 * n
),
grouped AS (
    SELECT CASE WHEN f.total_hours > c.p90_hours THEN 'slow (top 10%)' ELSE 'the rest' END AS grp, f.*
    FROM finished f CROSS JOIN cutoff c
),
steps AS (   -- one row per return per step ("unpivot")
    SELECT grp, 1 AS step_order, 'received -> checked' AS step, wait_check    AS hours FROM grouped
    UNION ALL
    SELECT grp, 2,               'checked -> decided',          wait_decision          FROM grouped
    UNION ALL
    SELECT grp, 3,               'decided -> done',             wait_restock           FROM grouped
),
step_ranked AS (
    SELECT grp, step_order, step, hours,
           ROW_NUMBER() OVER (PARTITION BY grp, step ORDER BY hours) AS rn,
           COUNT(*)     OVER (PARTITION BY grp, step)                AS n
    FROM steps
)
SELECT grp,
       step,
       ROUND(MIN(CASE WHEN rn >= 0.5 * n THEN hours END), 1) AS median_hours
FROM step_ranked
GROUP BY grp, step_order, step
ORDER BY grp, step_order;
