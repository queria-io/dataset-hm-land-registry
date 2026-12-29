"""Build from the revised snapshot. Keep source files outside the catalog."""
import os
import calendar
import re
import shutil
import time
import urllib.request
from datetime import date
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

from dbt.cli.main import dbtRunner
from prepare import directory

DATA = Path("data")
ONS = "https://www.arcgis.com/sharing/rest/content/items/c30935856807445cb57da840abf54b29/data"
BASE = "https://price-paid-data.publicdata.landregistry.gov.uk"
COMPLETE = BASE + "/pp-complete.csv"
SINGLE = "https://www.gov.uk/government/statistical-data-sets/price-paid-data-single-file"
rules = {}


def request(url):
    time.sleep(1.1)
    return urllib.request.build_opener(NoRedirect).open(url, timeout=180)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def download(url, path):
    for _ in range(5):
        host = urlsplit(url).netloc
        if host not in rules:
            robot = RobotFileParser()
            try:
                with request(f"https://{host}/robots.txt") as response:
                    robot.parse(response.read().decode().splitlines())
            except HTTPError as exc:
                # Only the published PPD file may proceed after a 403 on robots.txt.
                # A denial on the data request itself always propagates.
                if exc.code == 404:
                    robot.allow_all = True
                elif exc.code == 403 and url == COMPLETE:
                    robot = None
                else:
                    raise
            if robot is not None:
                rules[host] = robot
        if host in rules and not rules[host].can_fetch("*", url):
            raise RuntimeError(f"robots.txt: {host}")
        try:
            response = request(url)
        except HTTPError as exc:
            if exc.code in (301, 302, 303, 307, 308):
                url = urllib.parse.urljoin(url, exc.headers["Location"])
                continue
            raise
        tmp = path.with_suffix(".part")
        with response, tmp.open("wb") as out:
            while chunk := response.read(8 << 20):
                if shutil.disk_usage(path.parent).free < 5_500_000_000:
                    raise RuntimeError("Low disk space")
                out.write(chunk)
            if not out.tell() or out.tell() != int(response.headers.get("Content-Length", out.tell())):
                raise ValueError("Incomplete download")
        tmp.replace(path)
        return
    raise RuntimeError("Too many redirects")


def release_month(page):
    match = re.search(r'href="[^"]*/price-paid-data-([a-z]+)-(\d{4})"', page)
    if not match:
        raise ValueError("Cannot determine the current Price Paid release")
    number = list(calendar.month_name).index(match[1].capitalize())
    return f"{match[2]}-{number:02d}"


def fetch():
    DATA.mkdir(exist_ok=True)
    if not os.getenv("OFFLINE"):
        page = DATA / "downloads.html"
        download("https://www.gov.uk/government/statistical-data-sets/price-paid-data-downloads", page)
        current = release_month(page.read_text())
        if os.environ.setdefault("RELEASE_MONTH", current) != current:
            raise ValueError("The snapshot is revised in place. Check RELEASE_MONTH.")
    month = date.fromisoformat(os.environ["RELEASE_MONTH"] + "-01")
    sales = DATA / "sales"
    sales.mkdir(parents=True, exist_ok=True)
    if not os.environ.get("OFFLINE"):
        index = DATA / "single.html"
        download(SINGLE, index)
        if f'href="{COMPLETE}"' not in index.read_text():
            raise ValueError("Check the official CSV link before downloading")
        if any(p.name != "pp-complete.csv" for p in sales.glob("*.csv")):
            raise ValueError("Keep annual samples outside the full build directory")
        download(COMPLETE, sales / "pp-complete.csv")
        if not (DATA / "ons.zip").exists():
            download(ONS, DATA / "ons.zip")
    files = {p.name for p in sales.glob("*.csv")}
    if files != {"pp-complete.csv"}:
        start = int(os.getenv("FIRST_YEAR", "1995"))
        end = int(os.getenv("LAST_YEAR", month.year))
        if not files or end > month.year or files != {f"pp-{y}.csv" for y in range(start, end + 1)}:
            raise ValueError("Use one complete CSV or a contiguous annual sample")
    if any(p.stat().st_size == 0 for p in sales.glob("*.csv")):
        raise ValueError("Empty file")
    directory()


def main():
    if os.environ.get("FDL_WORKING") and (os.getenv("FIRST_YEAR", "1995") != "1995" or os.getenv("OFFLINE")):
        raise ValueError("Publish only complete online builds")
    fetch()
    runner = dbtRunner()
    for command in (["deps"], ["build"], ["docs", "generate"]):
        if not runner.invoke(command).success:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
