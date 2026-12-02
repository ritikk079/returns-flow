-- 03 Backlog per day
-- Question: how many returns are waiting at the end of each day?
--
-- backlog today = backlog yesterday + came in today - finished today
-- A running total, SUM() OVER (ORDER BY day), does this in one step.
-- A recursive CTE builds the calendar so days with nothing still appear.
-- Clean returns only.

WITH RECURSIVE calendar(day) AS (
    SELECT DATE('2026-01-01')
    UNION ALL
    SELECT DATE(day, '+1 day') FROM calendar WHERE day < '2026-06-30'
),
came_in AS (
    SELECT DATE(received_at) AS day, COUNT(*) AS n
    FROM return_times WHERE has_issue = 0
    GROUP BY 1
),
finished AS (
    SELECT DATE(finished_at) AS day, COUNT(*) AS n
    FROM return_times WHERE has_issue = 0 AND finished_at IS NOT NULL
    GROUP BY 1
),
waiting_check AS (
    -- of the backlog, how many have not even been checked yet
    SELECT c.day, COUNT(rt.return_id) AS n
    FROM calendar c
    LEFT JOIN return_times rt
           ON rt.has_issue = 0
          AND DATE(rt.received_at) <= c.day
          AND (rt.checked_at IS NULL OR DATE(rt.checked_at) > c.day)
    GROUP BY c.day
)
SELECT c.day,
       COALESCE(i.n, 0)                                                AS came_in,
       COALESCE(f.n, 0)                                                AS finished,
       SUM(COALESCE(i.n, 0) - COALESCE(f.n, 0)) OVER (ORDER BY c.day)  AS backlog,
       w.n                                                             AS not_yet_checked
FROM calendar c
LEFT JOIN came_in       i ON i.day = c.day
LEFT JOIN finished      f ON f.day = c.day
LEFT JOIN waiting_check w ON w.day = c.day
ORDER BY c.day;
