SELECT *
FROM {{ source('raw_api', 'lap_times') }}
