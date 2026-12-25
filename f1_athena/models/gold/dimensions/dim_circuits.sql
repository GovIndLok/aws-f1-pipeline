WITH hist_circuits AS (
    SELECT
        circuitId,
        lower(TRIM(circuitRef)) AS circuitRef,
        name AS circuitName,
        location AS circuitLocation,
        country,
        lat AS latitude,
        lng AS longitude,
        alt AS altitude
    FROM {{ ref('silver_circuits') }}
),

max_id AS (
    SELECT COALESCE(MAX(circuitId), 0) AS max_circuit_id
    FROM hist_circuits
),

new_api_circuits AS (
    SELECT
        (SELECT max_circuit_id FROM max_id)
            + ROW_NUMBER() OVER (ORDER BY a.circuitRef) AS circuitId,
        a.circuitRef,
        a.name AS circuitName,
        a.location AS circuitLocation,
        a.country,
        a.lat AS latitude,
        a.lng AS longitude,
        a.alt AS altitude
    FROM {{ ref('silver_api_circuits') }} a
    LEFT JOIN hist_circuits h
        ON a.circuitRef = h.circuitRef
    WHERE h.circuitId IS NULL
)

SELECT * FROM hist_circuits
UNION ALL
SELECT * FROM new_api_circuits
