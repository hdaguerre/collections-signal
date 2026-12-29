"""NCUA 5300 Call Report quarterly data: download, cache and load. The only module that touches NCUA files."""
import io
import re
import zipfile
from pathlib import Path

import pandas as pd
import requests

URL = "https://www.ncua.gov/files/publications/analysis/call-report-data-{quarter}.zip"
QUARTER = re.compile(r"^(20\d\d)-(03|06|09|12)$")

# Call Report account -> our column. Amounts in dollars; charge-offs and recoveries are year to date.
ACCOUNTS = {
    "FS220.txt": {
        "ACCT_010": "assets",
        "ACCT_025B": "loans",
        "ACCT_041B": "delinquent_amount",  # two months or more
        "ACCT_020B": "early_amount",  # one to less than two months: the calls that still cure a loan
        "ACCT_083": "members",
        "ACCT_550": "charged_off_ytd",
        "ACCT_551": "recovered_ytd",
    },
    "FS220A.txt": {
        "ACCT_041A": "delinquent_loans",  # number of loans two months or more delinquent
    },
}
PROFILE = {"CU_NUMBER": "charter", "CU_NAME": "name", "CITY": "city", "STATE": "state"}


def check_quarter(quarter: str) -> str:
    if not QUARTER.match(quarter):
        raise ValueError(f"quarter must look like 2026-09 (a quarter-end month), got {quarter!r}")
    return quarter


def prior_year(quarter: str) -> str:
    year, month = check_quarter(quarter).split("-")
    return f"{int(year) - 1}-{month}"


def fetch(quarter: str, cache: Path, session: requests.Session | None = None) -> Path:
    """The quarter's zip, downloaded once into `cache`."""
    path = cache / f"call-report-data-{check_quarter(quarter)}.zip"
    if path.exists():
        return path
    cache.mkdir(parents=True, exist_ok=True)
    http = session or requests
    response = http.get(URL.format(quarter=quarter), headers={"User-Agent": "collections-signal"}, timeout=120)
    response.raise_for_status()
    if not response.content.startswith(b"PK"):
        raise ValueError(f"{quarter}: NCUA did not return a zip file")
    path.write_bytes(response.content)
    return path


def _read(archive: zipfile.ZipFile, name: str) -> pd.DataFrame:
    members = {Path(n).name.upper(): n for n in archive.namelist()}
    if name.upper() not in members:
        raise ValueError(f"{name} is missing from the call report zip")
    frame = pd.read_csv(io.BytesIO(archive.read(members[name.upper()])), dtype=str, encoding="latin-1")
    frame.columns = [c.strip().upper() for c in frame.columns]  # NCUA mixes ACCT_ and Acct_
    return frame


def load(path: Path) -> pd.DataFrame:
    """One row per credit union, with the profile columns and the accounts above as numbers."""
    with zipfile.ZipFile(path) as archive:
        frame = _read(archive, "FOICU.txt")
        missing = set(PROFILE) - set(frame.columns)
        if missing:
            raise ValueError(f"FOICU.txt lacks {sorted(missing)}")
        frame = frame[list(PROFILE)].rename(columns=PROFILE)
        for name, accounts in ACCOUNTS.items():
            part = _read(archive, name)
            missing = set(accounts) - set(part.columns)
            if missing:
                raise ValueError(f"{name} lacks {sorted(missing)}")
            part = part[["CU_NUMBER", *accounts]].rename(columns={"CU_NUMBER": "charter", **accounts})
            frame = frame.merge(part, on="charter", how="inner", validate="one_to_one")
    for column in [c for a in ACCOUNTS.values() for c in a.values()]:
        frame[column] = pd.to_numeric(frame[column], errors="raise")
    for column in ("charter", "name", "city", "state"):
        frame[column] = frame[column].str.strip()
    if frame.empty:
        raise ValueError(f"{path.name}: no credit unions after joining the files")
    return frame
