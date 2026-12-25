WITH deduplicated AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY lower(TRIM(constructorref))
            ORDER BY _loaded_at DESC, season DESC
        ) AS row_num
    FROM {{ ref('bronze_api_constructors') }}
    WHERE constructorref IS NOT NULL
),

cleaned AS (
    SELECT
        lower(COALESCE(NULLIF(TRIM(constructorref), ''), 'unknown')) AS constructorRef,
        COALESCE(NULLIF(TRIM(name), ''), 'unknown') AS constructorName,
        COALESCE(NULLIF(TRIM(nationality), ''), 'unknown') AS nationality,
        NULLIF(TRIM(url), '') AS wikipediaUrl,
        source_system,
        _loaded_at
    FROM deduplicated
    WHERE row_num = 1
),

lineage_deduped AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY constructor_ref
            ORDER BY rebrand_year_start DESC NULLS LAST, lineage_sequence DESC
        ) AS lin_row_num
    FROM {{ ref('seed_constructor_lineage') }}
)

SELECT
    c.constructorRef,
    c.constructorName,
    c.nationality,
    c.wikipediaUrl,
    COALESCE(lin.team_lineage_id, c.constructorRef || '_lineage') AS team_lineage_id,
    COALESCE(lin.root_team_name, c.constructorName) AS root_team_name,
    COALESCE(lin.lineage_sequence, 1) AS lineage_sequence,
    lin.rebrand_year_start,
    lin.rebrand_year_end,
    lin.predecessor_lineage_id,
    lin.succession_type,
    lin.rebrand_notes,
    CASE WHEN lin.constructor_ref IS NOT NULL THEN TRUE ELSE FALSE END AS is_part_of_lineage,
    CASE WHEN lin.lineage_sequence > 1 THEN TRUE ELSE FALSE END AS is_rebrand,
    CASE WHEN lin.predecessor_lineage_id IS NOT NULL THEN TRUE ELSE FALSE END AS is_successor_team,
    CASE WHEN lin.rebrand_year_end IS NULL THEN TRUE ELSE FALSE END AS is_current_name,
    c.source_system,
    c._loaded_at
FROM cleaned c
LEFT JOIN lineage_deduped lin
    ON c.constructorRef = lin.constructor_ref
   AND lin.lin_row_num = 1
