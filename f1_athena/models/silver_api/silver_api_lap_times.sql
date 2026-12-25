WITH deduplicated AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY season, race_round, lower(TRIM(driverid)), lap
            ORDER BY _loaded_at DESC
        ) AS row_num
    FROM {{ ref('bronze_api_lap_times') }}
    WHERE season IS NOT NULL AND race_round IS NOT NULL AND driverid IS NOT NULL AND lap IS NOT NULL
)

SELECT
    season,
    race_round,
    lower(TRIM(driverid)) AS driverRef,
    TRY_CAST(lap AS INT) AS lap,
    TRY_CAST(position AS INT) AS position,
    CASE
        WHEN regexp_like(time, '^[0-9]') THEN time
        ELSE NULL
    END AS timeDisplay,
    CASE
        WHEN time LIKE '%:%' THEN
            CAST(ROUND(
                (TRY_CAST(SPLIT_PART(time, ':', 1) AS DOUBLE) * 60 * 1000)
                + (TRY_CAST(SPLIT_PART(time, ':', 2) AS DOUBLE) * 1000)
            ) AS BIGINT)
        ELSE NULL
    END AS milliseconds,
    source_system,
    _loaded_at
FROM deduplicated
WHERE row_num = 1
