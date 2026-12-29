from pathlib import Path
from zipfile import ZipFile
import shutil
import duckdb


def directory():
    root = Path("data/postcodes")
    root.mkdir(exist_ok=True)
    with ZipFile("data/ons.zip") as archive:
        for name in archive.namelist():
            if name.startswith("Data/multi_csv/") and name.endswith(".csv") and not name.endswith("_BT.csv"):
                with archive.open(name) as source, (root / Path(name).name).open("wb") as out:
                    shutil.copyfileobj(source, out)
    db = duckdb.connect()
    db.execute("""
        copy (select pcds, lad26cd, lsoa21cd from read_csv('data/postcodes/*.csv', all_varchar=true)
              where ctry26cd in ('E92000001','W92000004') and pcds not like 'BT%')
        to 'data/lookup.parquet'
    """)
    counts = db.sql("""select count(*), count(distinct pcds), count(distinct lad26cd),
        count(distinct lsoa21cd) from 'data/lookup.parquet'""").fetchall()[0]
    print(counts)
    if counts[0] != counts[1] or counts[2:] != (318, 35672):
        raise ValueError("Unexpected November 2026 postcode coverage")
    db.close()


if __name__ == "__main__":
    directory()
