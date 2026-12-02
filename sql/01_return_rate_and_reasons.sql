-- 01 Return rate and reasons
-- Question: which merchants and categories get the most returns, and why?
--
-- Return rate = returns / units sold.
-- All 12,000 returns count here (data errors are about scan times,
-- not about whether the return happened).

-- 01a: per merchant, with its most common reason
WITH sold AS (
    SELECT p.merchant_id, SUM(s.units_sold) AS units_sold
    FROM sales s
    JOIN products p ON p.product_id = s.product_id
    GROUP BY p.merchant_id
),
returned AS (
    SELECT merchant_id, COUNT(*) AS returns
    FROM returns
    GROUP BY merchant_id
),
reason_rank AS (
    SELECT merchant_id, reason, COUNT(*) AS n,
           ROW_NUMBER() OVER (PARTITION BY merchant_id ORDER BY COUNT(*) DESC, reason) AS rn
    FROM returns
    GROUP BY merchant_id, reason
)
SELECT m.merchant_name,
       m.main_category,
       so.units_sold,
       re.returns,
       ROUND(100.0 * re.returns / so.units_sold, 1)  AS return_rate_pct,
       rr.reason                                     AS top_reason,
       ROUND(100.0 * rr.n / re.returns, 1)           AS top_reason_pct
FROM merchants m
JOIN sold        so ON so.merchant_id = m.merchant_id
JOIN returned    re ON re.merchant_id = m.merchant_id
JOIN reason_rank rr ON rr.merchant_id = m.merchant_id AND rr.rn = 1
ORDER BY return_rate_pct DESC;

-- 01b: reasons per product category, as a share of that category's returns
SELECT p.category,
       r.reason,
       COUNT(*) AS returns,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY p.category), 1) AS share_pct
FROM returns r
JOIN products p ON p.product_id = r.product_id
GROUP BY p.category, r.reason
ORDER BY p.category, returns DESC;

-- 01c: the 10 products with the highest return rate (at least 50 units sold)
SELECT p.product_id,
       m.merchant_name,
       p.category,
       SUM(s.units_sold)                                   AS units_sold,
       (SELECT COUNT(*) FROM returns r WHERE r.product_id = p.product_id) AS returns,
       ROUND(100.0 * (SELECT COUNT(*) FROM returns r WHERE r.product_id = p.product_id)
             / SUM(s.units_sold), 1)                       AS return_rate_pct
FROM products p
JOIN sales     s ON s.product_id = p.product_id
JOIN merchants m ON m.merchant_id = p.merchant_id
GROUP BY p.product_id
HAVING SUM(s.units_sold) >= 50
ORDER BY return_rate_pct DESC
LIMIT 10;
