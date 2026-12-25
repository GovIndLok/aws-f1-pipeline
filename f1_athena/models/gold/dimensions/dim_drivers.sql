WITH hist_drivers AS (
    SELECT
        driverId,
        lower(TRIM(driverRef)) AS driverRef,
        forename,
        surname,
        nationality,
        dob
    FROM {{ ref('silver_drivers') }}
),

max_id AS (
    SELECT COALESCE(MAX(driverId), 0) AS max_driver_id
    FROM hist_drivers
),

new_api_drivers AS (
    SELECT
        (SELECT max_driver_id FROM max_id)
            + ROW_NUMBER() OVER (ORDER BY a.driverRef) AS driverId,
        a.driverRef,
        a.forename,
        a.surname,
        a.nationality,
        a.dob
    FROM {{ ref('silver_api_drivers') }} a
    LEFT JOIN hist_drivers h
        ON a.driverRef = h.driverRef
    WHERE h.driverId IS NULL
),

all_drivers AS (
    SELECT * FROM hist_drivers
    UNION ALL
    SELECT * FROM new_api_drivers
),

all_driver_nums AS (
    SELECT
        d.driverRef,
        n.driverNumber,
        n.endYear AS raceYear,
        n.endRound AS raceRound
    FROM {{ ref('silver_driver_num') }} n
    JOIN hist_drivers d
        ON n.driverId = d.driverId

    UNION ALL

    SELECT
        r.driverRef,
        CAST(r.number AS VARCHAR) AS driverNumber,
        CAST(r.season AS INT) AS raceYear,
        CAST(r.race_round AS INT) AS raceRound
    FROM {{ ref('silver_api_results') }} r
    WHERE r.number IS NOT NULL
),

latest_num AS (
    SELECT
        driverRef,
        driverNumber AS currentNumber,
        raceYear AS lastRaceSeason
    FROM (
        SELECT
            driverRef,
            driverNumber,
            raceYear,
            raceRound,
            ROW_NUMBER() OVER (
                PARTITION BY driverRef
                ORDER BY raceYear DESC, raceRound DESC
            ) AS rn
        FROM all_driver_nums
    ) ranked
    WHERE rn = 1
),

max_season AS (
    SELECT MAX(year) AS currentSeason
    FROM (
        SELECT year FROM {{ ref('silver_races') }}
        UNION ALL
        SELECT CAST(year AS INT) AS year FROM {{ ref('silver_api_races') }}
    ) seasons
)

SELECT
    d.driverId,
    d.driverRef,
    d.forename,
    d.surname,
    d.forename || ' ' || d.surname AS fullName,
    d.nationality,
    d.dob,
    lin.currentNumber,
    lin.lastRaceSeason,
    CASE
        WHEN lin.lastRaceSeason = (SELECT currentSeason FROM max_season)
        THEN TRUE
        ELSE FALSE
    END AS Active
FROM all_drivers d
LEFT JOIN latest_num lin
    ON d.driverRef = lin.driverRef
