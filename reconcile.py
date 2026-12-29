"""Compare the inputs of the mart after one COU month with revised snapshots."""
from pathlib import Path
import sys
import duckdb


def check(db):
    # Project only fields that determine the entire output. Check both directions.
    for table in ("previous", "delta", "revised"):
        count = db.sql(f"select count(*)-count(distinct id) from {table}").fetchall()[0][0]
        if count:
            raise ValueError(f"{table}: {count} duplicate or missing keys")
    if db.sql("""
        select count(*) from delta d left join previous p using(id)
        where d.status is null or d.status not in ('A','C','D')
          or (d.status='A') <> (p.id is null)
    """).fetchall()[0][0]:
        raise ValueError("Unexpected monthly action")
    diff = db.sql("""
        with updated as (
            select p.* exclude(status) from previous p anti join delta using(id)
            union all select * exclude(status) from delta where status in ('A','C')
        ), expected as (select * exclude(status) from revised)
        select count(*) from (
          (from updated except all from expected)
          union all (from expected except all from updated)
        )
    """).fetchall()[0][0]
    print("different rows", diff)
    if diff:
        raise ValueError("Monthly changes do not match revised data")


if __name__ == "__main__":
    db = duckdb.connect()
    raw = Path("models/housing/raw/raw_sales.sql").read_text()
    for table, path in zip(("previous", "delta", "revised"), sys.argv[1:], strict=True):
        sql = raw.replace("data/sales/*.csv", path.replace("'", "''"))
        db.execute(f"""create view {table} as select id, price, transfer_date, postcode,
                       kind, new_flag, category, status from ({sql})""")
    check(db)
