"""Writes scored accounts to HubSpot: a company record and one task for its owner. The only module that calls HubSpot.

Reruns are safe: the company is found by its NCUA charter number, and a task is created once per quarter.
"""
from datetime import datetime, timezone
from html import escape

import requests

from .routing import Route
from .signals import Account

API = "https://api.hubapi.com/crm/v3"
GROUP = {"name": "collections_signal", "label": "Collections signal (NCUA)"}
KEY = "ncua_charter_number"
TASK_TO_COMPANY = 192  # HubSpot-defined association type: task -> company


def _property(name: str, label: str, kind: str = "number", unique: bool = False, options=None) -> dict:
    types = {"number": ("number", "number"), "text": ("string", "text"), "textarea": ("string", "textarea"),
             "select": ("enumeration", "select")}
    type_, field = types[kind]
    p = {"name": name, "label": label, "type": type_, "fieldType": field, "groupName": GROUP["name"],
         "hasUniqueValue": unique}
    if options:
        p["options"] = [{"label": o, "value": o, "displayOrder": i} for i, o in enumerate(options)]
    return p


PROPERTIES = [
    _property(KEY, "NCUA charter number", "text", unique=True),
    _property("cs_quarter", "Collections signal quarter", "text"),
    _property("cs_tier", "Collections signal tier", "select", options=["A", "B"]),
    _property("cs_points", "Collections signal points"),
    _property("cs_reasons", "Collections signal reasons", "textarea"),
    _property("cs_members", "Members (NCUA)"),
    _property("cs_delinquent_loans", "Loans 2+ months delinquent (NCUA)"),
    _property("cs_delinquency_rate", "Delinquency rate (%)"),
    _property("cs_delinquency_change_pts", "Delinquency change on a year earlier (pts)"),
    _property("cs_early_stage_share", "Loans 1-2 months late (% of loans)"),
    _property("cs_charge_off_rate", "Net charge-off rate, annualized (%)"),
    _property("cs_territory", "Collections signal territory", "text"),
    _property("cs_brief", "Account brief", "textarea"),
    _property("cs_task_quarter", "Collections signal task created for quarter", "text"),
]


def company(a: Account, quarter: str, route: Route, brief: dict) -> dict:
    p = {
        "name": a.name.title(),
        "city": a.city.title(),
        "state": a.state,
        "industry": "BANKING",
        KEY: a.charter,
        "cs_quarter": quarter,
        "cs_tier": a.tier,
        "cs_points": a.points,
        "cs_reasons": "\n".join(a.reasons),
        "cs_members": a.members,
        "cs_delinquent_loans": a.delinquent_loans,
        "cs_delinquency_rate": round(a.delinquency * 100, 2),
        "cs_early_stage_share": round(a.early_share * 100, 2),
        "cs_charge_off_rate": round(a.charge_off_rate * 100, 2),
        "cs_territory": route.territory,
        "cs_brief": f"Why now: {brief['why_now']}\nOpener: {brief['opener']}\nAsk: {brief['question']}",
    }
    if a.change_pp is not None:
        p["cs_delinquency_change_pts"] = round(a.change_pp, 2)
    return {"properties": p}


def task(a: Account, quarter: str, route: Route, brief: dict, owner_id: str) -> dict:
    subject = (f"Collections signal: call {a.name.title()}" if route.action == "rep task"
               else f"Review: is {a.name.title()} worth a rep's time?")
    # HubSpot renders task bodies as rich text: escape everything, break lines with <br>.
    lines = [f"Tier {a.tier}, {a.points} point(s), {quarter} call report.", *(f"- {r}" for r in a.reasons), "",
             f"Why now: {brief['why_now']}", f"Opener: {brief['opener']}", f"Ask: {brief['question']}"]
    body = "<br>".join(escape(line) for line in lines)
    return {"properties": {
        "hs_task_subject": subject,
        "hs_task_body": body,
        "hs_task_status": "NOT_STARTED",
        "hs_task_priority": "HIGH" if route.action == "rep task" else "MEDIUM",
        "hs_task_type": "CALL" if route.action == "rep task" else "TODO",
        "hs_timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "hubspot_owner_id": owner_id,
    }}


class HubSpot:
    def __init__(self, token: str, session: requests.Session | None = None):
        self._session = session or requests.Session()
        self._headers = {"Authorization": f"Bearer {token}"}

    def _call(self, method: str, path: str, **kwargs) -> dict:
        r = self._session.request(method, f"{API}{path}", headers=self._headers, timeout=30, **kwargs)
        if r.status_code >= 400:
            raise RuntimeError(f"HubSpot {method} {path}: {r.status_code} {r.text[:300]}")
        return r.json() if r.content else {}

    def ensure_schema(self) -> int:
        """Creates the property group and any missing properties. Returns how many properties were new."""
        groups = {g["name"] for g in self._call("GET", "/properties/companies/groups")["results"]}
        if GROUP["name"] not in groups:
            self._call("POST", "/properties/companies/groups", json=GROUP)
        have = {p["name"] for p in self._call("GET", "/properties/companies")["results"]}
        missing = [p for p in PROPERTIES if p["name"] not in have]
        for p in missing:
            self._call("POST", "/properties/companies", json=p)
        return len(missing)

    def owner_ids(self, emails: set[str]) -> dict[str, str]:
        """HubSpot owner id per email. Fails on an email that isn't a user in the portal."""
        out, after = {}, None
        while True:
            page = self._call("GET", "/owners", params={"limit": 100, **({"after": after} if after else {})})
            out.update({o["email"].lower(): o["id"] for o in page["results"] if o.get("email")})
            after = page.get("paging", {}).get("next", {}).get("after")
            if not after:
                break
        missing = {e for e in emails if e.lower() not in out}
        if missing:
            raise ValueError(f"not HubSpot users in this portal: {sorted(missing)}")
        return {e: out[e.lower()] for e in emails}

    def upsert(self, record: dict) -> tuple[str, str, dict]:
        """Updates the company with this charter number, or creates it. Returns (id, "updated"|"created", old props)."""
        charter = record["properties"][KEY]
        query = {"filterGroups": [{"filters": [{"propertyName": KEY, "operator": "EQ", "value": charter}]}],
                 "properties": ["cs_task_quarter"], "limit": 1}
        found = self._call("POST", "/objects/companies/search", json=query).get("results", [])
        if found:
            self._call("PATCH", f"/objects/companies/{found[0]['id']}", json=record)
            return found[0]["id"], "updated", found[0].get("properties", {})
        created = self._call("POST", "/objects/companies", json=record)
        return created["id"], "created", {}

    def add_task(self, company_id: str, body: dict, quarter: str) -> str:
        body = body | {"associations": [{"to": {"id": company_id}, "types": [
            {"associationCategory": "HUBSPOT_DEFINED", "associationTypeId": TASK_TO_COMPANY}]}]}
        created = self._call("POST", "/objects/tasks", json=body)
        self._call("PATCH", f"/objects/companies/{company_id}", json={"properties": {"cs_task_quarter": quarter}})
        return created["id"]
