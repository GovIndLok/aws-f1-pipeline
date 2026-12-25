WITH deduplicated AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY year, round
            ORDER BY _loaded_at DESC
        ) AS row_num
    FROM {{ ref('bronze_api_races') }}
    WHERE year IS NOT NULL AND round IS NOT NULL
)

SELECT
    year,
    round,
    lower(TRIM(circuitid)) AS circuitRef,
    NULLIF(TRIM(name), '') AS name,
    TRY_CAST(NULLIF(TRIM(date), '') AS DATE) AS raceDate,
    NULLIF(TRIM(time), '') AS raceTime,
    TRY(
        DATE_PARSE(
            CASE
                WHEN regexp_like(date, '^[0-9]{4}-[0-9]{2}-[0-9]{2}$')
                 AND regexp_like(time, '^[0-9]{2}:[0-9]{2}:[0-9]{2}$')
                THEN date || ' ' || time
                ELSE NULL
            END,
            '%Y-%m-%d %H:%i:%s'
        )
    ) AS race_timestamp,
    NULLIF(TRIM(url), '') AS url,
    TRY_CAST(NULLIF(TRIM(fp1_date), '') AS DATE) AS fp1_date,
    NULLIF(TRIM(fp1_time), '') AS fp1_time,
    TRY_CAST(NULLIF(TRIM(fp2_date), '') AS DATE) AS fp2_date,
    NULLIF(TRIM(fp2_time), '') AS fp2_time,
    TRY_CAST(NULLIF(TRIM(fp3_date), '') AS DATE) AS fp3_date,
    NULLIF(TRIM(fp3_time), '') AS fp3_time,
    TRY_CAST(NULLIF(TRIM(quali_date), '') AS DATE) AS quali_date,
    NULLIF(TRIM(quali_time), '') AS quali_time,
    TRY_CAST(NULLIF(TRIM(sprint_date), '') AS DATE) AS sprint_date,
    NULLIF(TRIM(sprint_time), '') AS sprint_time,
    source_system,
    _loaded_at
FROM deduplicated
WHERE row_num = 1
