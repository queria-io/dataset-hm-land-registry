"""Exercise generated populations in a temporary project without downloading sales."""
import os
import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import yaml
from reconcile import check
from compare import compare


def verify(root):
    for name in ("models", "ci", "tests", "macros"):
        shutil.copytree(name, root / name)
    (root / "shared").symlink_to(Path("shared").resolve())
    shutil.copy(".dbtignore", root)
    shutil.copy("dbt_project.yml", root)
    (root / "data/sales").mkdir(parents=True)
    db = duckdb.connect()
    db.execute(f"""copy (select 'TEST' as pcds, 'E09000001' as lad26cd, 'E01000001' as lsoa21cd)
        to '{root}/data/lookup.parquet'""")
    db.execute(f"""copy (select row_number() over (), i*1000+y, make_date(y,1,1),'TEST',kind,flag,
        null,null,null,null,null,null,null,null,category,'A'
        from unnest(['D','S','T','F']) k(kind),unnest(['Y','N']) f(flag),
        unnest(['A','B']) c(category),range(1,12) r(i),range(1995,2027) years(y)
        where i<=if(flag='Y',9,10) and (category='A' or y>=2014))
        to '{root}/data/sales/generated.csv' (header false)""")
    db.close()
    subprocess.run(["dbt","build","--profiles-dir","ci"],cwd=root,check=True,
                   env=dict(os.environ,RELEASE_MONTH="2026-01"))
    db = duckdb.connect(str(root / "target/hm_land_registry.duckdb"))
    table = "housing.prices_by_area_annual"
    spec = yaml.safe_load(Path("models/housing/mart/housing_prices_by_area_annual.fdl.yml").read_text())
    assert db.sql("from "+table).columns == [c["name"] for c in spec["columns"] if c["description"]["ja"]]
    assert db.sql(f"""select count(*), countif(is_provisional),countif(is_suppressed),
        countif(sales=10 and median_price_gbp=5500+year and lower_quartile_gbp=3250+year
          and upper_quartile_gbp=7750+year) from {table}""").fetchall()==[(2025,180,540,540)]
    for sql in re.findall(r"```sql\n(.*?)```",Path("README.md").read_text(),re.S):
        print("README",len(db.sql(sql).fetchall()))
    # 公開表に余分な列が入った場合を、値を入れずに検査する。
    guard = (root / "target/compiled/hm_land_registry/tests/public_columns.sql").read_text()
    db.execute(f"alter table {table} add column postcode varchar")
    assert db.sql(guard).fetchall() == [("postcode",)]
    db.execute(f"alter table {table} drop column postcode")
    assert not db.sql(guard).fetchall()
    print("public column guard passed")
    if Path("data/hpi.csv").exists():
        print("Generated sales only")
        compare(db, root)
    db.execute("""
      create temp table previous as select i as id,i as amount,'A' as status from range(300) r(i);
      create temp table delta as select i as id,i+1 as amount,
          case when i<100 then 'D' when i<200 then 'C' else 'A' end as status
          from range(400) r(i) where i<200 or i>=300;
      create temp table revised as select i as id,i+if(i between 200 and 299,0,1) as amount,
          'A' as status from range(100,400) r(i)
    """)
    check(db)
    db.execute("update revised set amount=0 where id<110")
    try:
        check(db)
    except ValueError:
        print("negative control passed")
    else:
        raise AssertionError("Missing differences")


if __name__=="__main__":
    with TemporaryDirectory() as folder:
        verify(Path(folder))
