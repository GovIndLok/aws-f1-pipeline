WITH hist_races AS (
    SELECT
        raceId,
        circuitId,
        year,
        round,
        name AS raceName,
        TRY_CAST(NULLIF(TRIM(CAST(raceDate AS VARCHAR)), '') AS DATE) AS raceDate,
        raceTime
    FROM {{ ref('silver_races') }}
),

max_id AS (
    SELECT COALESCE(MAX(raceId), 0) AS max_race_id
    FROM hist_races
),

new_api_races AS (
    SELECT
        (SELECT max_race_id FROM max_id)
            + ROW_NUMBER() OVER (ORDER BY a.year, a.round) AS raceId,
        c.circuitId,
        CAST(a.year AS INT) AS year,
        CAST(a.round AS INT) AS round,
        a.name AS raceName,
        a.raceDate,
        a.raceTime
    FROM {{ ref('silver_api_races') }} a
    LEFT JOIN hist_races h
        ON CAST(a.year AS INT) = h.year
       AND CAST(a.round AS INT) = h.round
    LEFT JOIN {{ ref('dim_circuits') }} c
        ON a.circuitRef = c.circuitRef
    WHERE h.raceId IS NULL
)

SELECT * FROM hist_races
UNION ALL
SELECT * FROM new_api_races
