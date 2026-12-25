SELECT *
FROM {{ source('raw_api', 'constructor_results') }}
