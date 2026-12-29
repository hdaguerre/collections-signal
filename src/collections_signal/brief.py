"""The account brief a rep reads before reaching out. The only module that calls a model.

The model writes; code checks. Every number in a brief must be one of the account's facts, or the brief is
rejected and the template brief is used instead. A brief never reaches HubSpot unchecked.
"""
import json
import re
import time

import requests

from .signals import Account, facts

URL = "https://openrouter.ai/api/v1/chat/completions"
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
MARKUP = re.compile(r"[<>]|https?://|www\.", re.I)  # a brief is plain text: no tags, no links

SYSTEM = """You prepare account briefs for a seller of voice AI agents that make and take collections calls for
banks and credit unions (early-stage reminders, promise-to-pay, payment plans), inside the compliance rules those
institutions work under.

You get one credit union's public call report facts as JSON. Return only JSON with three keys:
- "why_now": one sentence on why this account is worth a call this quarter, using the facts.
- "opener": one sentence a seller could open with, about their collections workload, not about our product.
- "question": one discovery question about how their team handles early-stage delinquencies today.

Rules: use only numbers that appear in the facts, written exactly as given. No other numbers, no percentages you
work out yourself, no claims about the credit union beyond the facts. Plain words, no hype."""


def template(a: Account) -> dict:
    """The brief without a model: the reasons as written by the scoring rules."""
    f = facts(a)
    return {
        "why_now": f"{a.name}: " + "; ".join(a.reasons) + ".",
        "opener": f"{f['delinquent_loans']} loans two months or more late is a lot of calls for one collections team.",
        "question": "Who calls members in the first 30 to 60 days today, and what share of those calls gets answered?",
        "source": "template",
    }


def numbers_ok(brief: dict, allowed: dict) -> bool:
    """True when every number in the brief's text is one of the facts' numbers."""
    known = {n.replace(",", "") for v in allowed.values() for n in NUMBER.findall(str(v))}
    text = " ".join(str(brief.get(k, "")) for k in ("why_now", "opener", "question"))
    return all(n.replace(",", "") in known for n in NUMBER.findall(text))


def _post(payload: dict, key: str, session: requests.Session, tries: int = 3) -> dict:
    for attempt in range(tries):
        r = session.post(URL, json=payload, timeout=60, headers={"Authorization": f"Bearer {key}"})
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(2 ** attempt)
            continue
        r.raise_for_status()
        return r.json()
    r.raise_for_status()
    raise RuntimeError(f"OpenRouter kept failing with {r.status_code}")


def write(a: Account, key: str, model: str, session: requests.Session | None = None) -> dict:
    """A checked model brief, or the template brief when the model's numbers don't match the facts twice."""
    http = session or requests.Session()
    allowed = facts(a)
    payload = {
        "model": model,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "system", "content": SYSTEM},
                     {"role": "user", "content": json.dumps(allowed)}],
    }
    for _ in range(2):
        try:
            content = _post(payload, key, http)["choices"][0]["message"]["content"]
            brief = json.loads(content[content.find("{"): content.rfind("}") + 1])
        except (ValueError, KeyError, IndexError):
            continue
        fields = [brief.get(k) for k in ("why_now", "opener", "question")]
        if all(isinstance(v, str) and v.strip() and not MARKUP.search(v) for v in fields) \
                and numbers_ok(brief, allowed):
            return {k: brief[k].strip() for k in ("why_now", "opener", "question")} | {"source": model}
    return template(a) | {"source": "template (model brief failed the number check)"}
