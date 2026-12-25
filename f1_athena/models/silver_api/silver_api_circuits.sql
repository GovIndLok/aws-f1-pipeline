WITH deduplicated AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY lower(TRIM(circuitref))
            ORDER BY _loaded_at DESC, season DESC, race_round DESC
        ) AS row_num
    FROM {{ ref('bronze_api_circuits') }}
    WHERE circuitref IS NOT NULL
)

SELECT
    lower(TRIM(circuitref)) AS circuitRef,
    NULLIF(TRIM(name), '') AS name,
    NULLIF(TRIM(location), '') AS location,
    NULLIF(TRIM(country), '') AS country,
    CAST(lat AS DECIMAL(10, 7)) AS lat,
    CAST(lng AS DECIMAL(10, 7)) AS lng,
    alt,
    NULLIF(TRIM(url), '') AS url,
    source_system,
    _loaded_at
FROM deduplicated
WHERE row_num = 1
