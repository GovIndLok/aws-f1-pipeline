WITH deduplicated AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY season, race_round, lower(TRIM(driverid))
            ORDER BY _loaded_at DESC
        ) AS row_num
    FROM {{ ref('bronze_api_sprint_results') }}
    WHERE season IS NOT NULL AND race_round IS NOT NULL AND driverid IS NOT NULL
)

SELECT
    r.season,
    r.race_round,
    lower(TRIM(r.driverid)) AS driverRef,
    lower(TRIM(r.constructorid)) AS constructorRef,
    TRY_CAST(r.number AS INT) AS number,
    TRY_CAST(r.grid AS INT) AS grid,
    TRY_CAST(r.position AS INT) AS finishPosition,
    NULLIF(TRIM(CAST(r.positiontext AS VARCHAR)), '') AS resultCode,
    TRY_CAST(r.positionorder AS INT) AS finishOrder,
    CAST(r.points AS DOUBLE) AS points,
    TRY_CAST(r.laps AS INT) AS laps,
    CASE
        WHEN regexp_like(r.time, '^[+]?[0-9]') THEN r.time
        ELSE NULL
    END AS timeDisplay,
    TRY_CAST(r.milliseconds AS BIGINT) AS timeMilliseconds,
    TRY_CAST(r.fastestlap AS INT) AS fastestLap,
    TRY_CAST(r.fastestlaprank AS INT) AS fastestLapRank,
    NULLIF(TRIM(r.fastestlaptime), '') AS fastestLapTimeDisplay,
    CASE
        WHEN r.fastestlaptime LIKE '%:%' THEN
            (TRY_CAST(SPLIT_PART(r.fastestlaptime, ':', 1) AS DOUBLE) * 60 * 1000)
            + (TRY_CAST(SPLIT_PART(r.fastestlaptime, ':', 2) AS DOUBLE) * 1000)
        ELSE NULL
    END AS fastestLapTimeMilliseconds,
    TRY_CAST(r.fastestlapspeed AS DOUBLE) AS fastestLapSpeed,
    NULLIF(TRIM(r.status), '') AS statusText,
    s.statusId,
    r.source_system,
    r._loaded_at
FROM deduplicated r
LEFT JOIN {{ ref('status') }} s
    ON lower(TRIM(r.status)) = lower(TRIM(s.status))
WHERE r.row_num = 1
