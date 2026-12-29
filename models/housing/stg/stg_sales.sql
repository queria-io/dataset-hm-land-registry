select id, price::bigint as price, transfer_date::date as sold,
    replace(upper(postcode), ' ', '') as postcode, kind, new_flag, category
from {{ ref('raw_sales') }}
where kind in ('D','S','T','F') and category in ('A','B') and new_flag in ('Y','N')
    and transfer_date::date between date '1995-01-01' and last_day(date '{{ env_var("RELEASE_MONTH") }}-01')
