-- stg_prices drops only exact key repeats, and the source has none; any difference needs a look.
{{ config(severity='warn') }}
select raw_rows, stg_rows
from (select count(*) as raw_rows from {{ source('raw', 'prices') }})
cross join (select count(*) as stg_rows from {{ ref('stg_prices') }})
where raw_rows != stg_rows
