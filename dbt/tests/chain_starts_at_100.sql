-- Every staple's index starts at 100 in its first counted month.
select commodity, chained_index
from {{ ref('int_staple_chain') }}
where prev_month is null and abs(chained_index - 100) > 1e-9
