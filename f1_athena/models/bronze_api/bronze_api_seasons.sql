SELECT *
FROM {{ source('raw_api', 'seasons') }}
