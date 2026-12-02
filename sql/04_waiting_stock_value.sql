-- 04 Value of stock waiting
-- Question: how much money is tied up in returns that cannot be sold yet,
--           and how old is it?
--
-- Snapshot at the end of each month: every clean return that had arrived
-- but was not yet restocked or written off. Value = product price.
-- Age = days since it was received.

WITH snapshots(snapshot_date) AS (
    VALUES ('2026-01-31'), ('2026-02-28'), ('2026-03-31'),
           ('2026-04-30'), ('2026-05-31'), ('2026-06-30')
),
waiting AS (
    SELECT s.snapshot_date,
           rt.price,
           julianday(s.snapshot_date || ' 23:59:59') - julianday(rt.received_at) AS age_days
    FROM snapshots s
    JOIN return_times rt
      ON rt.has_issue = 0
     AND rt.received_at <= s.snapshot_date || ' 23:59:59'
     AND (rt.finished_at IS NULL OR rt.finished_at > s.snapshot_date || ' 23:59:59')
)
SELECT snapshot_date,
       CASE
           WHEN age_days < 3  THEN '1: 0-2 days'
           WHEN age_days < 8  THEN '2: 3-7 days'
           WHEN age_days < 15 THEN '3: 8-14 days'
           ELSE                    '4: 15+ days'
       END                    AS age_group,
       COUNT(*)               AS items,
       ROUND(SUM(price), 0)   AS value_eur
FROM waiting
GROUP BY snapshot_date, age_group
ORDER BY snapshot_date, age_group;
