{# 公開できる列を固定する。列の追加・改名には公開範囲の見直しが必要。 #}
{% set prices = ref('housing_prices_by_area_annual') %}
with expected(column_name) as (
    values ('area_level'), ('area_code'), ('year'), ('category'), ('property_type'),
        ('new_build'), ('sales'), ('threshold'), ('is_suppressed'),
        ('lower_quartile_gbp'), ('median_price_gbp'), ('upper_quartile_gbp'),
        ('release_month'), ('is_provisional'), ('source_url')
), actual as (
    select column_name from information_schema.columns
    where table_catalog = '{{ prices.database }}' and table_schema = '{{ prices.schema }}'
        and table_name = '{{ prices.identifier }}'
)
select column_name from expected full join actual using (column_name)
where expected.column_name is null or actual.column_name is null
