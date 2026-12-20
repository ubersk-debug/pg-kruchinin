WITH srez AS (SELECT %(as_of)s::date AS dt)
SELECT v.vydacha_id, v.data_vydachi, v.srok_sdachi AS srok_vozvrata,
       CASE WHEN v.data_vozvrata <= srez.dt THEN v.data_vozvrata END AS data_vozvrata,
       k.zhanr, k.tema,
       CASE WHEN k.zhanr = c.lyubimyy_zhanr OR k.tema = c.lyubimaya_tema
           THEN 1 ELSE 0 END AS v_predpochteniyah,
       rh.loans AS prior_reader_loans, rh.known AS prior_reader_known,
       rh.late AS prior_reader_late, bh.loans AS prior_book_loans,
       bh.rating AS prior_book_mean_rating,
       CASE
           WHEN v.data_vozvrata <= srez.dt THEN (v.data_vozvrata > v.srok_sdachi)::int
           WHEN v.srok_sdachi < srez.dt THEN 1
       END AS target
FROM vydacha AS v
JOIN kniga AS k USING (kniga_id)
JOIN chitatel AS c USING (chitatel_id)
CROSS JOIN srez
CROSS JOIN LATERAL (
    SELECT count(*) AS loans, count(*) FILTER (WHERE
        p.data_vozvrata < v.data_vydachi OR p.srok_sdachi < v.data_vydachi
    ) AS known, count(*) FILTER (WHERE p.srok_sdachi < v.data_vydachi
        AND (p.data_vozvrata IS NULL OR p.data_vozvrata > p.srok_sdachi)
    ) AS late
    FROM vydacha AS p
    WHERE p.chitatel_id = v.chitatel_id AND p.data_vydachi < v.data_vydachi
) AS rh
CROSS JOIN LATERAL (
    SELECT count(*) AS loans,
        round(avg(p.otsenka) FILTER (WHERE p.data_vozvrata < v.data_vydachi), 3) AS rating
    FROM vydacha AS p
    WHERE p.kniga_id = v.kniga_id AND p.data_vydachi < v.data_vydachi
) AS bh
WHERE v.data_vydachi <= srez.dt
ORDER BY v.data_vydachi, v.vydacha_id;
