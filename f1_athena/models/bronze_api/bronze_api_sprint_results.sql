SELECT *
FROM {{ source('raw_api', 'sprint_results') }}
