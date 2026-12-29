"""Turns two quarters of call report rows into scored accounts. Code decides fit, timing and tier; no network.

The rules are written down here, in one place, so a seller can read why an account is on the list.
"""
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

# Fit: big enough that collections calls are a team's daily work, not a side task.
MIN_MEMBERS = 50_000
MIN_DELINQUENT_LOANS = 250

# Timing: each rule met adds a point. Cutoffs sit near the top quartile of credit unions that pass fit (Sep 2026).
RISING_PP = 0.10  # delinquency rate up at least 0.10 percentage points on a year earlier
EARLY_SHARE = 0.010  # loans one to two months late, as a share of all loans
CHARGE_OFF_RATE = 0.0075  # net charge-offs, annualized, as a share of loans
HIGH_VOLUME = 1_000  # loans two months or more late

TIER_A = 3  # points needed for a rep task; 1-2 points go to a person's review queue


@dataclass(frozen=True)
class Account:
    charter: str
    name: str
    city: str
    state: str
    assets: float
    members: int
    loans: float
    delinquent_loans: int
    delinquency: float  # share of loans two months or more late
    delinquency_prior: float | None
    early_share: float
    charge_off_rate: float
    points: int
    tier: str  # "A" rep task, "B" review queue, "C" not written anywhere
    reasons: tuple[str, ...] = field(default_factory=tuple)

    @property
    def change_pp(self) -> float | None:
        if self.delinquency_prior is None:
            return None
        return (self.delinquency - self.delinquency_prior) * 100

    @property
    def change_shown(self) -> float | None:
        """The change between the two rates as shown (2 decimals), so it matches a reader's own subtraction."""
        if self.delinquency_prior is None:
            return None
        return round(round(self.delinquency * 100, 2) - round(self.delinquency_prior * 100, 2), 2) + 0.0  # no -0.0


def _ratio(top: pd.Series, bottom: pd.Series) -> pd.Series:
    return (top / bottom.where(bottom > 0)).replace([np.inf, -np.inf], np.nan)


def table(current: pd.DataFrame, prior: pd.DataFrame, month: int) -> pd.DataFrame:
    """Rates per credit union. `month` is the quarter-end month, used to annualize year-to-date charge-offs."""
    if month not in (3, 6, 9, 12):
        raise ValueError(f"month must be a quarter end, got {month}")
    was = prior.assign(delinquency_prior=_ratio(prior["delinquent_amount"], prior["loans"]))
    t = current.merge(was[["charter", "delinquency_prior"]], on="charter", how="left")
    t["delinquency"] = _ratio(t["delinquent_amount"], t["loans"])
    t["early_share"] = _ratio(t["early_amount"], t["loans"])
    t["charge_off_rate"] = _ratio(t["charged_off_ytd"] - t["recovered_ytd"], t["loans"]) * 12 / month
    return t


def score(row: pd.Series) -> tuple[int, str, tuple[str, ...]]:
    """Points, tier and the plain-language reason for each point. Fit failures are tier C with no points."""
    if row["members"] < MIN_MEMBERS or row["delinquent_loans"] < MIN_DELINQUENT_LOANS or pd.isna(row["delinquency"]):
        return 0, "C", ()
    reasons = []
    prior = row["delinquency_prior"]
    if pd.notna(prior) and (row["delinquency"] - prior) * 100 >= RISING_PP:
        reasons.append(f"delinquency up {(row['delinquency'] - prior) * 100:.2f} pts on a year earlier")
    if pd.notna(row["early_share"]) and row["early_share"] >= EARLY_SHARE:
        reasons.append(f"{row['early_share'] * 100:.2f}% of loans are one to two months late")
    if pd.notna(row["charge_off_rate"]) and row["charge_off_rate"] >= CHARGE_OFF_RATE:
        reasons.append(f"net charge-offs at {row['charge_off_rate'] * 100:.2f}% of loans, annualized")
    if row["delinquent_loans"] >= HIGH_VOLUME:
        reasons.append(f"{int(row['delinquent_loans']):,} loans two months or more late")
    points = len(reasons)
    tier = "A" if points >= TIER_A else "B" if points else "C"
    return points, tier, tuple(reasons)


def accounts(t: pd.DataFrame) -> list[Account]:
    """Every credit union that passes fit, best first: tier, then points, then delinquent loan count."""
    out = []
    for _, row in t.iterrows():
        points, tier, reasons = score(row)
        if tier == "C":
            continue
        out.append(Account(
            charter=row["charter"], name=row["name"], city=row["city"], state=row["state"],
            assets=float(row["assets"]), members=int(row["members"]), loans=float(row["loans"]),
            delinquent_loans=int(row["delinquent_loans"]), delinquency=float(row["delinquency"]),
            delinquency_prior=None if pd.isna(row["delinquency_prior"]) else float(row["delinquency_prior"]),
            early_share=float(row["early_share"]), charge_off_rate=float(row["charge_off_rate"]),
            points=points, tier=tier, reasons=reasons,
        ))
    return sorted(out, key=lambda a: (a.tier, -a.points, -a.delinquent_loans))


def facts(a: Account) -> dict:
    """The only numbers a brief may use, already rounded the way they are shown."""
    f = {
        "name": a.name,
        "city": a.city,
        "state": a.state,
        "members": f"{a.members:,}",
        "assets": f"${a.assets / 1e9:.1f}B" if a.assets >= 1e9 else f"${a.assets / 1e6:.0f}M",
        "delinquent_loans": f"{a.delinquent_loans:,}",
        "delinquency_rate": f"{a.delinquency * 100:.2f}%",
        "early_stage_share": f"{a.early_share * 100:.2f}%",
        "net_charge_off_rate": f"{a.charge_off_rate * 100:.2f}%",
    }
    if a.change_shown is not None:
        f["delinquency_rate_a_year_earlier"] = f"{a.delinquency_prior * 100:.2f}%"
        f["change_in_points"] = f"{a.change_shown:+.2f}" if a.change_shown else "0.00"
    return f
