WITH deduplicated AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY year
            ORDER BY _loaded_at DESC
        ) AS row_num
    FROM {{ ref('bronze_api_seasons') }}
    WHERE year IS NOT NULL
)

SELECT
    year,
    NULLIF(TRIM(url), '') AS url,
    source_system,
    _loaded_at
FROM deduplicated
WHERE row_num = 1
