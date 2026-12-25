WITH hist_results AS (
    SELECT
        r.resultId,
        r.raceId,
        r.driverId,
        r.constructorId,
        ra.circuitId,
        r.grid AS startPosition,
        r.finishPosition,
        r.resultCode AS finishTextCode,
        r.finshOrder AS finishOrder,
        CAST(r.points AS DOUBLE) AS points,
        r.laps AS lapCompleted,
        CAST(r.timeMilliseconds AS DOUBLE) / 1000.0 AS CompletionTimeSec,
        r.fastestLap,
        r.fastestLapRank,
        CAST(r.fastestLapTimeMilliseconds AS DOUBLE) / 1000.0 AS fastestLapTimeSec,
        CAST(r.fastestLapSpeed AS DOUBLE) AS fastestLapSpeed,
        st.statusId AS finishStatusId,
        st.status AS finishStatus
    FROM {{ ref('silver_results') }} r
    LEFT JOIN {{ ref('silver_races') }} ra
        ON r.raceId = ra.raceId
    LEFT JOIN {{ ref('status') }} st
        ON r.statusId = st.statusId
),

max_id AS (
    SELECT COALESCE(MAX(resultId), 0) AS max_result_id
    FROM hist_results
),

api_results AS (
    SELECT
        CAST((SELECT max_result_id FROM max_id)
            + ROW_NUMBER() OVER (ORDER BY r.season, r.race_round, r.finishOrder, r.driverRef) AS INT) AS resultId,
        ra.raceId,
        d.driverId,
        c.constructorId,
        ra.circuitId,
        r.grid AS startPosition,
        r.finishPosition,
        r.resultCode AS finishTextCode,
        r.finishOrder,
        CAST(r.points AS DOUBLE) AS points,
        r.laps AS lapCompleted,
        CAST(r.timeMilliseconds AS DOUBLE) / 1000.0 AS CompletionTimeSec,
        r.fastestLap,
        r.fastestLapRank,
        CAST(r.fastestLapTimeMilliseconds AS DOUBLE) / 1000.0 AS fastestLapTimeSec,
        CAST(r.fastestLapSpeed AS DOUBLE) AS fastestLapSpeed,
        COALESCE(r.statusId, -1) AS finishStatusId,
        COALESCE(st.status, r.statusText, 'Unknown') AS finishStatus
    FROM {{ ref('silver_api_results') }} r
    INNER JOIN {{ ref('dim_races') }} ra
        ON CAST(r.season AS INT) = ra.year
       AND CAST(r.race_round AS INT) = ra.round
    INNER JOIN {{ ref('dim_drivers') }} d
        ON r.driverRef = d.driverRef
    INNER JOIN {{ ref('dim_constructors') }} c
        ON r.constructorRef = c.constructorRef
    LEFT JOIN {{ ref('status') }} st
        ON r.statusId = st.statusId
    LEFT JOIN hist_results h
        ON ra.raceId = h.raceId
       AND d.driverId = h.driverId
    WHERE h.resultId IS NULL
)

SELECT * FROM hist_results
UNION ALL
SELECT * FROM api_results
