"""Read only aggregate data. Report differences in percentage points."""
from pathlib import Path
import duckdb
from main import download

HPI = "https://publicdata.landregistry.gov.uk/market-trend-data/house-price-index-data/UK-HPI-full-file-2026-10.csv"


def compare(db, output=Path("target")):
    if not Path("data/hpi.csv").exists():
        download(HPI, Path("data/hpi.csv"))
    db.execute("""
      create temp table official as
      select AreaCode as area_code, year(Date) as year, avg("Index") as hpi
      from read_csv('data/hpi.csv', dateformat='%d/%m/%Y')
      where left(AreaCode,3) in ('E06','E07','E08','E09','W06')
      group by all having count(distinct Date)=12 and count("Index")=12;
      create temp table annual as
      select area_code, year, hpi,
        max(median_price_gbp) filter (property_type='ALL') as price,
        max(sales) filter (property_type='ALL') as volume,
        coalesce(max(sales) filter (property_type='F'),0)/volume as flat_share,
        coalesce(max(sales) filter (property_type='D'),0)/volume as detached_share
      from housing.prices_by_area_annual join official using(area_code,year)
      where area_level='local_authority' and category='A' and new_build='ALL'
        and not is_provisional group by all;
      create temp table mix as
      select area_code, year, sum(sales) as total,
             sum(sales) filter (new_build='Y') / sum(sales) as new_share
      from housing.prices_by_area_annual
      where area_level='local_authority' and category='A' and new_build<>'ALL'
        and property_type='ALL' group by all;
      create temp table changes as
      select a.area_code,a.year,a.volume,b.volume as previous_volume,
        100*(a.price/b.price-1) as price_change,100*(a.hpi/b.hpi-1) as hpi_change,
        price_change-hpi_change as gap,
        100*(a.flat_share-b.flat_share) as flat_shift,
        100*(a.detached_share-b.detached_share) as detached_shift,
        100*(coalesce(m.new_share,0)-coalesce(n.new_share,0)) as new_shift
      from annual a join annual b on a.area_code=b.area_code and a.year=b.year+1
      join mix m on m.area_code=a.area_code and m.year=a.year
      join mix n on n.area_code=b.area_code and n.year=b.year
      where a.price is not null and b.price is not null;

    """)
    db.sql("from changes order by abs(gap) desc").write_csv(str(output / "comparison.csv"), header=True)
    print("HPI complete years", db.sql("select count(*) from official").fetchall())
    print("pairs, correlation, median absolute gap, gaps > 10 pp",
          db.sql("select count(*),corr(price_change,hpi_change),median(abs(gap)),countif(abs(gap)>10) from changes").fetchall())
    if not db.sql("from changes limit 1").fetchall():
        raise ValueError("No comparable years")


if __name__ == "__main__":
    compare(duckdb.connect("target/hm_land_registry.duckdb", read_only=True))
