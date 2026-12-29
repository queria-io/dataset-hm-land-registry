{# 各年を独立した文で集計して、分位点の計算に使ったメモリを翌年に持ち越さない。
   モデルの SQL 単体でも同じ表を返せるよう、コメントを境に前半の CTE を一時表にする。 #}
{% materialization by_year, adapter='duckdb' %}
    {% set parts = sql.split('/* annual aggregates */') %}
    {% if parts | length != 2 %}
        {{ exceptions.raise_compiler_error("Missing annual aggregate boundary") }}
    {% endif %}
    {% set destination = this.incorporate(type='table') %}
    {% call statement('locate') %}
        create temp table sales_by_year as {{ parts[0] }} select * from located order by year
    {% endcall %}
    {% set years = run_query('select distinct year from sales_by_year order by year').columns[0].values() %}
    {% if not years %}
        {{ exceptions.raise_compiler_error("Empty sales snapshot") }}
    {% endif %}
    {% for y in years %}
        {% call statement('year_' ~ y) %}
            {% if loop.first %}create temp table annual_results as
            {% else %}insert into annual_results{% endif %}
            with located as (from sales_by_year where year = {{ y }}) {{ parts[1] }}
        {% endcall %}
    {% endfor %}
    {% call statement('main') %}
        create or replace table {{ destination }} as
        from annual_results order by area_level, area_code, year, category, property_type, new_build
    {% endcall %}
    {% do adapter.commit() %}
    {{ return({'relations': [destination]}) }}
{% endmaterialization %}
