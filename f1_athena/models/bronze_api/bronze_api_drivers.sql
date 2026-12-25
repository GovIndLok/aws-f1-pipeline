SELECT *
FROM {{ source('raw_api', 'drivers') }}
