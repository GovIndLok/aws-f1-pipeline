WITH hist_constructors AS (
    SELECT
        constructorId,
        lower(TRIM(constructorRef)) AS constructorRef,
        constructorName,
        nationality AS constructorNationality,
        wikipediaUrl AS constructorUrl,
        root_team_name AS rootTeamName,
        team_lineage_id AS teamLineageId,
        is_rebrand AS rebrand,
        is_successor_team AS successorTeam,
        is_current_name AS currentName
    FROM (
        SELECT
            *,
            ROW_NUMBER() OVER (
                PARTITION BY constructorId
                ORDER BY rebrand_year_start DESC NULLS LAST, lineage_sequence DESC
            ) AS rn
        FROM {{ ref('silver_constructors') }}
    ) ranked
    WHERE rn = 1
),

max_id AS (
    SELECT COALESCE(MAX(constructorId), 0) AS max_constructor_id
    FROM hist_constructors
),

new_api_constructors AS (
    SELECT
        (SELECT max_constructor_id FROM max_id)
            + ROW_NUMBER() OVER (ORDER BY a.constructorRef) AS constructorId,
        a.constructorRef,
        a.constructorName,
        a.nationality AS constructorNationality,
        a.wikipediaUrl AS constructorUrl,
        a.root_team_name AS rootTeamName,
        a.team_lineage_id AS teamLineageId,
        a.is_rebrand AS rebrand,
        a.is_successor_team AS successorTeam,
        a.is_current_name AS currentName
    FROM {{ ref('silver_api_constructors') }} a
    LEFT JOIN hist_constructors h
        ON a.constructorRef = h.constructorRef
    WHERE h.constructorId IS NULL
)

SELECT * FROM hist_constructors
UNION ALL
SELECT * FROM new_api_constructors
