{{ config(materialized='by_year') }}
with located as materialized (
    select year(sold) as year, category, kind, new_flag, price, authority, lsoa
    from {{ ref('stg_sales') }}
    left join {{ ref('stg_postcodes') }} using (postcode)
) /* annual aggregates */ , grouped as (
    select year, category,
        case when grouping(lsoa)=0 then 'lsoa' when grouping(authority)=0 then 'local_authority'
            else 'england_and_wales' end as area_level,
        case when grouping(lsoa)=0 then lsoa when grouping(authority)=0 then authority
            else 'GB-EW' end as area_code,
        coalesce(kind,'ALL') as property_type, coalesce(new_flag,'ALL') as new_build,
        count(*) as sales, quantile_cont(price, [0.25,0.5,0.75]) as q
    from located
    group by year, category, grouping sets ((authority),(lsoa),()), cube(kind,new_flag)
)
select area_level, area_code, year, category, property_type, new_build, sales,
    10 as threshold, sales < threshold as is_suppressed,
    case when not is_suppressed then q[1] end as lower_quartile_gbp,
    case when not is_suppressed then q[2] end as median_price_gbp,
    case when not is_suppressed then q[3] end as upper_quartile_gbp,
    date '{{ env_var("RELEASE_MONTH") }}-01' as release_month,
    year >= year(release_month - interval 1 month) as is_provisional,
    'https://www.gov.uk/government/statistical-data-sets/price-paid-data-downloads' as source_url
from grouped where area_code is not null
