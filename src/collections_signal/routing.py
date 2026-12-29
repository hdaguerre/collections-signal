"""Who gets the account. Rules only, no network: territory by state, tier decides rep or reviewer."""
import json
from dataclasses import dataclass
from pathlib import Path

from .signals import Account


@dataclass(frozen=True)
class Route:
    territory: str
    owner_email: str
    action: str  # "rep task" or "review"


class Routing:
    def __init__(self, config: dict):
        self._territory = {s: t for t, states in config["territories"].items() for s in states}
        dupes = sum(len(v) for v in config["territories"].values()) - len(self._territory)
        if dupes:
            raise ValueError(f"{dupes} state(s) sit in more than one territory")
        missing = set(config["territories"]) - set(config["owners"])
        if missing:
            raise ValueError(f"territories with no owner: {sorted(missing)}")
        self._owners = config["owners"]
        self._reviewer = config["reviewer"]

    @classmethod
    def from_file(cls, path: Path) -> "Routing":
        return cls(json.loads(path.read_text()))

    def emails(self) -> set[str]:
        return {*self._owners.values(), self._reviewer}

    def route(self, a: Account) -> Route:
        territory = self._territory.get(a.state)
        if territory is None or a.tier != "A":
            return Route(territory or "unassigned", self._reviewer, "review")
        return Route(territory, self._owners[territory], "rep task")
