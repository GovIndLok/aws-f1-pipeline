WITH deduplicated AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY season, race_round, lower(TRIM(driverid)), stop
            ORDER BY _loaded_at DESC
        ) AS row_num
    FROM {{ ref('bronze_api_pit_stops') }}
    WHERE season IS NOT NULL AND race_round IS NOT NULL AND driverid IS NOT NULL AND stop IS NOT NULL
)

SELECT
    season,
    race_round,
    lower(TRIM(driverid)) AS driverRef,
    TRY_CAST(stop AS INT) AS stop,
    TRY_CAST(lap AS INT) AS lap,
    NULLIF(TRIM(time), '') AS time,
    duration AS durationSeconds,
    CAST(ROUND(duration * 1000) AS BIGINT) AS milliseconds,
    source_system,
    _loaded_at
FROM deduplicated
WHERE row_num = 1
