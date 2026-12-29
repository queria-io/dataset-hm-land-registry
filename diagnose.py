"""Reweight both years to common sales counts, for large aggregate gaps only."""
from pathlib import Path
import duckdb


def diagnose():
    db = duckdb.connect(config={"threads": 3, "memory_limit": "6GB", "max_temp_directory_size": "6GB"})
    db.execute("create view source_sales as " + Path("models/housing/raw/raw_sales.sql").read_text())
    db.execute("""
        set preserve_insertion_order=false;
        create temp table gaps as from 'target/comparison.csv' where abs(gap)>10;
        create temp table relevant as
        select replace(l.pcds,' ','') as code,l.lsoa21cd,g.area_code,g.year,g.year-offset_year as sold
        from 'data/lookup.parquet' l join gaps g on l.lad26cd=g.area_code
        cross join range(2) offsets(offset_year);
        create temp table pairs as
        select g.area_code, g.year as end_year, s.sold, s.price, s.kind, s.new_flag, g.lsoa21cd
        from (select year(transfer_date::date) as sold,price::bigint as price,kind,new_flag,
                replace(upper(postcode),' ','') as code from source_sales
              where category='A' and kind in ('D','S','T','F') and new_flag in ('Y','N')) s
        join relevant g using(code,sold);
        create temp table results as
        with strata as (
          select *,countif(sold=end_year) over w as after_n,countif(sold<end_year) over w as before_n
          from pairs window w as (partition by area_code,end_year,lsoa21cd,kind,new_flag)
        ), weights as (
          select *,least(after_n,before_n)/if(sold=end_year,after_n,before_n) as weight
          from strata where least(after_n,before_n)>0
        ), log_means as (
          select area_code,end_year as year,
             100*(exp(sum(if(sold=end_year,1,-1)*weight*ln(price))
                   /sum(weight) filter(sold=end_year))-1) as geometric_change
          from weights group by all
        ), distribution as (
          select *,sum(weight) over (partition by area_code,end_year,sold order by price) as running,
                 sum(weight) over (partition by area_code,end_year,sold) as total
          from weights
        ), medians as (
          select area_code,end_year,sold,round(max(total)) as matched,
                 min(price) filter(running+1e-7>=total/2) as weighted_price
          from distribution group by all
        ), adjusted as (
          select area_code,end_year as year,min(matched) as matched_per_year,
                 100*(arg_max(weighted_price,sold)/arg_min(weighted_price,sold)-1) as adjusted_change
          from medians group by all having count(*)=2 and min(matched)>=10
        )
        select g.*,matched_per_year,adjusted_change,adjusted_change-hpi_change as adjusted_gap,
               geometric_change,geometric_change-hpi_change as geometric_gap
        from gaps g left join adjusted using(area_code,year)
        left join log_means using(area_code,year);
        copy (from results order by abs(gap) desc) to 'target/diagnostics.csv' (header);
    """)
    print("outliers, matched, reduced, within 10 pp, median absolute gap before/after",
          db.sql("""select count(*),count(adjusted_gap),countif(abs(adjusted_gap)<abs(gap)),
                 countif(abs(adjusted_gap)<=10),median(abs(gap)),median(abs(adjusted_gap)) from results""").fetchall())


if __name__ == "__main__":
    diagnose()
