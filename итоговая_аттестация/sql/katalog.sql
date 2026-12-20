WITH srez AS (SELECT %(as_of)s::date AS dt)
SELECT k.nazvanie AS title, k.avtor AS author, k.zhanr, k.tema,
       count(v.vydacha_id) AS loan_count,
       round(avg(v.otsenka) FILTER (WHERE v.data_vozvrata <= srez.dt), 2) AS mean_rating,
       coalesce(bool_or(v.data_vozvrata IS NULL OR v.data_vozvrata > srez.dt)
           FILTER (WHERE v.vydacha_id IS NOT NULL), false)::int AS on_loan
FROM kniga AS k
CROSS JOIN srez
LEFT JOIN vydacha AS v ON v.kniga_id = k.kniga_id AND v.data_vydachi <= srez.dt
GROUP BY k.kniga_id
ORDER BY k.nazvanie, k.kniga_id;
