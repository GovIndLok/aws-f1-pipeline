SELECT *
FROM {{ source('raw_api', 'constructor_standings') }}
