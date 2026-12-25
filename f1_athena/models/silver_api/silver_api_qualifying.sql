WITH deduplicated AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY season, race_round, lower(TRIM(driverid))
            ORDER BY _loaded_at DESC
        ) AS row_num
    FROM {{ ref('bronze_api_qualifying') }}
    WHERE season IS NOT NULL AND race_round IS NOT NULL AND driverid IS NOT NULL
)

SELECT
    season,
    race_round,
    lower(TRIM(driverid)) AS driverRef,
    lower(TRIM(constructorid)) AS constructorRef,
    TRY_CAST(number AS INT) AS number,
    TRY_CAST(position AS INT) AS position,
    NULLIF(TRIM(q1), '') AS q1,
    NULLIF(TRIM(q2), '') AS q2,
    NULLIF(TRIM(q3), '') AS q3,
    CASE
        WHEN q1 LIKE '%:%' THEN
            (TRY_CAST(SPLIT_PART(q1, ':', 1) AS DOUBLE) * 60)
            + TRY_CAST(SPLIT_PART(q1, ':', 2) AS DOUBLE)
        ELSE NULL
    END AS q1_sec,
    CASE
        WHEN q2 LIKE '%:%' THEN
            (TRY_CAST(SPLIT_PART(q2, ':', 1) AS DOUBLE) * 60)
            + TRY_CAST(SPLIT_PART(q2, ':', 2) AS DOUBLE)
        ELSE NULL
    END AS q2_sec,
    CASE
        WHEN q3 LIKE '%:%' THEN
            (TRY_CAST(SPLIT_PART(q3, ':', 1) AS DOUBLE) * 60)
            + TRY_CAST(SPLIT_PART(q3, ':', 2) AS DOUBLE)
        ELSE NULL
    END AS q3_sec,
    source_system,
    _loaded_at
FROM deduplicated
WHERE row_num = 1
