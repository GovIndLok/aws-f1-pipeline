WITH hist_lap_times AS (
    SELECT
        lt.raceId,
        lt.driverId,
        ra.circuitId,
        res.constructorId,
        lt.lap,
        lt.position,
        lt.timeDisplay AS lapTime,
        CAST(lt.milliseconds AS BIGINT) AS lapMS
    FROM {{ ref('silver_lap_times') }} lt
    LEFT JOIN {{ ref('silver_races') }} ra
        ON lt.raceId = ra.raceId
    LEFT JOIN {{ ref('silver_results') }} res
        ON lt.raceId = res.raceId
       AND lt.driverId = res.driverId
),

api_lap_times AS (
    SELECT
        ra.raceId,
        d.driverId,
        ra.circuitId,
        c.constructorId,
        lt.lap,
        lt.position,
        lt.timeDisplay AS lapTime,
        CAST(lt.milliseconds AS BIGINT) AS lapMS
    FROM {{ ref('silver_api_lap_times') }} lt
    INNER JOIN {{ ref('dim_races') }} ra
        ON CAST(lt.season AS INT) = ra.year
       AND CAST(lt.race_round AS INT) = ra.round
    INNER JOIN {{ ref('dim_drivers') }} d
        ON lt.driverRef = d.driverRef
    LEFT JOIN {{ ref('silver_api_results') }} res
        ON lt.season = res.season
       AND lt.race_round = res.race_round
       AND lt.driverRef = res.driverRef
    LEFT JOIN {{ ref('dim_constructors') }} c
        ON res.constructorRef = c.constructorRef
    LEFT JOIN hist_lap_times h
        ON ra.raceId = h.raceId
       AND d.driverId = h.driverId
       AND lt.lap = h.lap
    WHERE h.raceId IS NULL
)

SELECT * FROM hist_lap_times
UNION ALL
SELECT * FROM api_lap_times
