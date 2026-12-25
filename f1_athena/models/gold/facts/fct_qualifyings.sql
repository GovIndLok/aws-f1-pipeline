WITH hist_qualifyings AS (
    SELECT
        q.qualifyId,
        q.raceId,
        q.driverId,
        res.constructorId,
        ra.circuitId,
        q.position AS qualifyingPosition,
        CAST(q.q1_sec AS DOUBLE) AS q1Sec,
        CAST(q.q2_sec AS DOUBLE) AS q2Sec,
        CAST(q.q3_sec AS DOUBLE) AS q3Sec
    FROM {{ ref('silver_qualifyings') }} q
    LEFT JOIN {{ ref('silver_races') }} ra
        ON q.raceId = ra.raceId
    LEFT JOIN {{ ref('silver_results') }} res
        ON q.raceId = res.raceId
       AND q.driverId = res.driverId
),

max_id AS (
    SELECT COALESCE(MAX(qualifyId), 0) AS max_qualify_id
    FROM hist_qualifyings
),

api_qualifyings AS (
    SELECT
        CAST((SELECT max_qualify_id FROM max_id)
            + ROW_NUMBER() OVER (ORDER BY q.season, q.race_round, q.position, q.driverRef) AS INT) AS qualifyId,
        ra.raceId,
        d.driverId,
        c.constructorId,
        ra.circuitId,
        q.position AS qualifyingPosition,
        CAST(q.q1_sec AS DOUBLE) AS q1Sec,
        CAST(q.q2_sec AS DOUBLE) AS q2Sec,
        CAST(q.q3_sec AS DOUBLE) AS q3Sec
    FROM {{ ref('silver_api_qualifying') }} q
    INNER JOIN {{ ref('dim_races') }} ra
        ON CAST(q.season AS INT) = ra.year
       AND CAST(q.race_round AS INT) = ra.round
    INNER JOIN {{ ref('dim_drivers') }} d
        ON q.driverRef = d.driverRef
    INNER JOIN {{ ref('dim_constructors') }} c
        ON q.constructorRef = c.constructorRef
    LEFT JOIN hist_qualifyings h
        ON ra.raceId = h.raceId
       AND d.driverId = h.driverId
    WHERE h.qualifyId IS NULL
)

SELECT * FROM hist_qualifyings
UNION ALL
SELECT * FROM api_qualifyings
