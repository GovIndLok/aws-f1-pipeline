SELECT *
FROM {{ source('raw_api', 'races') }}
