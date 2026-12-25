WITH hist_pit_stops AS (
    SELECT
        ps.raceId,
        ps.driverId,
        ra.circuitId,
        res.constructorId,
        ps.stop,
        ps.lap,
        ps.time AS pitStopTime,
        CAST(ps.milliseconds AS BIGINT) AS pitStopMS
    FROM {{ ref('silver_pit_stops') }} ps
    LEFT JOIN {{ ref('silver_races') }} ra
        ON ps.raceId = ra.raceId
    LEFT JOIN {{ ref('silver_results') }} res
        ON ps.raceId = res.raceId
       AND ps.driverId = res.driverId
),

api_pit_stops AS (
    SELECT
        ra.raceId,
        d.driverId,
        ra.circuitId,
        c.constructorId,
        ps.stop,
        ps.lap,
        ps.time AS pitStopTime,
        CAST(ps.milliseconds AS BIGINT) AS pitStopMS
    FROM {{ ref('silver_api_pit_stops') }} ps
    INNER JOIN {{ ref('dim_races') }} ra
        ON CAST(ps.season AS INT) = ra.year
       AND CAST(ps.race_round AS INT) = ra.round
    INNER JOIN {{ ref('dim_drivers') }} d
        ON ps.driverRef = d.driverRef
    LEFT JOIN {{ ref('silver_api_results') }} res
        ON ps.season = res.season
       AND ps.race_round = res.race_round
       AND ps.driverRef = res.driverRef
    LEFT JOIN {{ ref('dim_constructors') }} c
        ON res.constructorRef = c.constructorRef
    LEFT JOIN hist_pit_stops h
        ON ra.raceId = h.raceId
       AND d.driverId = h.driverId
       AND ps.stop = h.stop
    WHERE h.raceId IS NULL
)

SELECT * FROM hist_pit_stops
UNION ALL
SELECT * FROM api_pit_stops
