SELECT *
FROM {{ source('raw_api', 'circuits') }}
