WITH deduplicated AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY season, race_round, lower(TRIM(constructorid))
            ORDER BY _loaded_at DESC
        ) AS row_num
    FROM {{ ref('bronze_api_constructor_results') }}
    WHERE season IS NOT NULL AND race_round IS NOT NULL AND constructorid IS NOT NULL
)

SELECT
    season,
    race_round,
    lower(TRIM(constructorid)) AS constructorRef,
    CAST(points AS DOUBLE) AS points,
    NULLIF(TRIM(status), '') AS status,
    source_system,
    _loaded_at
FROM deduplicated
WHERE row_num = 1
