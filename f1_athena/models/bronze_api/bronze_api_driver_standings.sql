SELECT *
FROM {{ source('raw_api', 'driver_standings') }}
