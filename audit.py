"""Check an official snapshot against the same release's COU and an annual file.

No addresses or identifiers leave the connection. This works without a prior
snapshot, so it checks final states only. Use reconcile.py for a prior snapshot.
"""
from pathlib import Path
import sys
import duckdb


def audit(snapshot, changes, annual, year):
    db = duckdb.connect(config={"threads": 3, "memory_limit": "7GB"})
    raw = Path("models/housing/raw/raw_sales.sql").read_text()
    for name, path in (("snapshot", snapshot), ("changes", changes), ("annual", annual)):
        sql = raw.replace("data/sales/*.csv", path.replace("'", "''"))
        db.execute(f"""create view {name} as select id, price, transfer_date, postcode,
                       kind, new_flag, category, status from ({sql})""")
    db.execute("create temp table delta as from changes")
    db.execute("create temp table sample as from annual")
    db.execute("""create temp table selected as
        select s.* from snapshot s left join delta d using (id)
        where d.id is not null or year(s.transfer_date::date)=?""", [year])
    db.execute("""create temp table current_month as
        select s.* exclude(status),d.status from selected s join delta d using(id)""")
    print("counts by action", db.sql("select status,count(*) from delta group by all order by 1").fetchall())
    print("annual rows", db.sql("select count(*) from sample").fetchall())
    for table in ("delta", "sample", "selected"):
        if db.sql(f"select count(*)-count(distinct id) from {table}").fetchall()[0][0]:
            raise ValueError(f"{table}: duplicate or missing ID")
    for label, left, right in (
        ("monthly", "from current_month", "from delta where status in ('A','C')"),
        ("annual", f"select * exclude(status) from selected where year(transfer_date::date)={year}",
         "select * exclude(status) from sample"),
    ):
        differences = db.sql(f"""select count(*) from (
            ({left} except all {right}) union all ({right} except all {left})
        )""").fetchall()[0][0]
        print(label, "differences", differences)
        if differences:
            raise ValueError("Unexpected snapshot contents")
    if db.sql("select count(*) from delta where status is null or status not in ('A','C','D')").fetchall()[0][0]:
        raise ValueError("Unknown action")


if __name__ == "__main__":
    audit(*sys.argv[1:4], int(sys.argv[4]))
