-- 00 Data checks
-- Question: which scans can we not trust?
--
-- Every return should be scanned once at each step, in this order:
--   1 received -> 2 checked -> 3 decided -> 4 restocked_or_written_off
-- We look for three problems:
--   duplicate_scan  the same step scanned more than once
--   missing_scan    a step is missing, but a LATER step exists
--                   (if only the last steps are missing, the return is
--                    simply still in progress, which is not an error)
--   out_of_order    a step has an earlier time than the step before it
--
-- Output: one row per problem (return_id, error_type, step).
-- tests.py checks this list equals data/planted_errors.csv exactly.

WITH steps(step, step_order) AS (
    VALUES ('received', 1), ('checked', 2), ('decided', 3), ('restocked_or_written_off', 4)
),

scans_numbered AS (
    SELECT s.return_id, s.step, st.step_order, s.scanned_at
    FROM scans s
    JOIN steps st ON st.step = s.step
),

duplicates AS (
    SELECT return_id, 'duplicate_scan' AS error_type, step
    FROM scans_numbered
    GROUP BY return_id, step
    HAVING COUNT(*) > 1
),

-- every step each return SHOULD have, up to its last scanned step
expected AS (
    SELECT r.return_id, st.step, st.step_order
    FROM (SELECT return_id, MAX(step_order) AS last_step
          FROM scans_numbered GROUP BY return_id) r
    JOIN steps st ON st.step_order < r.last_step
),

missing AS (
    SELECT e.return_id, 'missing_scan' AS error_type, e.step
    FROM expected e
    LEFT JOIN scans_numbered s
           ON s.return_id = e.return_id AND s.step = e.step
    WHERE s.return_id IS NULL
),

-- LAG looks at the previous step of the same return
with_previous AS (
    SELECT return_id, step, step_order, scanned_at,
           LAG(scanned_at) OVER (PARTITION BY return_id ORDER BY step_order) AS previous_scan
    FROM (SELECT DISTINCT return_id, step, step_order, scanned_at FROM scans_numbered)
),

out_of_order AS (
    SELECT return_id, 'out_of_order' AS error_type, step
    FROM with_previous
    WHERE scanned_at < previous_scan
)

SELECT * FROM duplicates
UNION ALL
SELECT * FROM missing
UNION ALL
SELECT * FROM out_of_order
ORDER BY return_id, error_type;
