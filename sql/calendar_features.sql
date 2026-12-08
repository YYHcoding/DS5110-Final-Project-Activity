-- Calendar features per listing per snapshot, using the 90 days after the scrape
WITH days AS (
    SELECT snapshot, listing_id, available,
           ROW_NUMBER() OVER (PARTITION BY snapshot, listing_id ORDER BY date) AS day_n
    FROM calendar
),
next90 AS (
    SELECT * FROM days WHERE day_n <= 90
),
runs AS (
    SELECT snapshot, listing_id, available,
           day_n - ROW_NUMBER() OVER (PARTITION BY snapshot, listing_id, available
                                      ORDER BY day_n) AS grp
    FROM next90
),
blocked_runs AS (
    SELECT snapshot, listing_id, COUNT(*) AS run_length
    FROM runs
    WHERE available = 0
    GROUP BY snapshot, listing_id, grp
)
SELECT a.snapshot,
       a.listing_id,
       a.share_available_90d,
       COALESCE(b.longest_blocked_90d, 0) AS longest_blocked_90d
FROM (SELECT snapshot, listing_id, AVG(available) AS share_available_90d
      FROM next90 GROUP BY snapshot, listing_id) a
LEFT JOIN (SELECT snapshot, listing_id, MAX(run_length) AS longest_blocked_90d
           FROM blocked_runs GROUP BY snapshot, listing_id) b
       USING (snapshot, listing_id);
