SELECT *
FROM {{ source('raw_api', 'results') }}
