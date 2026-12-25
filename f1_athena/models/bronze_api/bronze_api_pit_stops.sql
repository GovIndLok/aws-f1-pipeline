SELECT *
FROM {{ source('raw_api', 'pit_stops') }}
