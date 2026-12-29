"""Check the local mart and optionally copy just that table to a new database."""
import re
import sys
from pathlib import Path

import duckdb
import yaml

TABLE = "housing.prices_by_area_annual"


def validate(output=None):
    db = duckdb.connect(config={"threads": 2, "memory_limit": "6GB", "max_temp_directory_size": "6GB"})
    db.execute("attach 'target/hm_land_registry.duckdb' as hm_land_registry (read_only)")
    db.execute(f"create temp view mart as from hm_land_registry.{TABLE}")
    doc = yaml.safe_load(Path("models/housing/mart/housing_prices_by_area_annual.fdl.yml").read_text())
    assert db.sql("from mart").columns == [c["name"] for c in doc["columns"] if c["description"]["ja"]]
    keys = ",".join(doc["primary_key"])
    assert not db.sql(f"select {keys} from mart group by all having count(*)<>1 limit 1").fetchall()
    for sql in re.findall(r"```sql\n(.*?)```", Path("README.md").read_text(), re.S):
        print("README", len(db.sql(sql).fetchall()))
    print("level, rows, areas, first year, last year, suppressed, provisional, sales",
          db.sql("""select area_level,count(*),count(distinct area_code),min(year),max(year),
                 countif(is_suppressed),countif(is_provisional),
                 sum(sales) filter(property_type='ALL' and new_build='ALL')
                 from mart group by all order by area_level""").fetchall())
    if output:
        if Path(output).exists():
            raise FileExistsError(output)
        db.execute("attach '" + output.replace("'", "''") + "' as result")
        db.execute("create schema result.housing")
        db.execute(f"create table result.{TABLE} as from mart order by area_level,area_code,year,category,property_type,new_build")
        db.execute("detach result")
        with duckdb.connect(output, read_only=True) as copy:
            assert copy.sql("select table_schema,table_name from information_schema.tables").fetchall() == [tuple(TABLE.split("."))]
            assert copy.sql(f"select count(*) from {TABLE}").fetchall() == db.sql("select count(*) from mart").fetchall()


if __name__ == "__main__":
    validate(*sys.argv[1:])
