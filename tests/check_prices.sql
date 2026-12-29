select count(*) as failures from {{ ref('housing_prices_by_area_annual') }}
having count(*)=0 or countif(sales is null or threshold is distinct from 10 or is_suppressed is null
    or sales < 1 or is_suppressed <> (sales < 10)
    or (median_price_gbp is null) <> is_suppressed
    or (lower_quartile_gbp is null) <> is_suppressed
    or (upper_quartile_gbp is null) <> is_suppressed
    or lower_quartile_gbp > median_price_gbp or upper_quartile_gbp < median_price_gbp
    or lower_quartile_gbp <= 0) > 0
