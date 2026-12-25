WITH deduplicated AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY lower(TRIM(driverref))
            ORDER BY _loaded_at DESC, season DESC, race_round DESC
        ) AS row_num
    FROM {{ ref('bronze_api_drivers') }}
    WHERE driverref IS NOT NULL
)

SELECT
    lower(TRIM(driverref)) AS driverRef,
    TRY_CAST(permanentnumber AS INT) AS driverNumber,
    SUBSTR(NULLIF(TRIM(code), ''), 1, 3) AS driverCode,
    NULLIF(TRIM(forename), '') AS forename,
    NULLIF(TRIM(surname), '') AS surname,
    TRY_CAST(NULLIF(TRIM(dob), '') AS DATE) AS dob,
    NULLIF(TRIM(nationality), '') AS nationality,
    NULLIF(TRIM(url), '') AS url,
    source_system,
    _loaded_at
FROM deduplicated
WHERE row_num = 1
