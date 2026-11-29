"""Offline checks: the matchers, the runbook fits the pinned contract, drift is caught."""

from __future__ import annotations

import copy

import pytest

from soc_demo.cli import TOUR
from soc_demo.contract import Contract, ContractDrift
from soc_demo.director import Director, RunbookFailed, dig, holds, load, validate

# Every route the director calls. If the app stops publishing one, this fails before CI runs it.
USED = [
    ("get", "/openapi.json"),
    ("get", "/api/meta"),
    ("get", "/api/cases"),
    ("get", "/api/cases/{wf_id}"),
    ("get", "/api/cases/{wf_id}/history"),
    ("get", "/api/intake"),
    ("get", "/api/report"),
    ("post", "/api/report"),
    ("post", "/api/seed"),
    ("post", "/api/alerts"),
    ("post", "/api/chaos"),
    ("post", "/api/caption"),
]


def test_dig_and_holds():
    case = {"evidence": [{"source": "splunk"}, {"source": "lookup_exemptions"}], "soar": None}
    assert dig(case, "evidence[].source") == ["splunk", "lookup_exemptions"]
    assert holds(dig(case, "evidence[].source"), {"contains": "lookup_exemptions"})
    assert not holds(dig(case, "soar.created"), {"equals": False})
    assert holds([3], {"at_least": 2}) and not holds([], {})


def test_analyst_aliases():
    director = Director()
    director.roster = ["vihag", "aisha", "ben"]
    assert director.analyst("@assignee", "ben") == "ben"
    assert director.analyst("@next", "ben") == "vihag"
    assert director.analyst("@other", "vihag") == "aisha"


def test_every_route_the_director_uses_is_published():
    contract = Contract.pinned()
    for method, path in USED:
        assert path == "/openapi.json" or contract.has(method, path), (method, path)


def test_the_tour_fits_the_contract():
    tour = load(TOUR)
    validate(tour, Contract.pinned())
    assert len(tour["steps"]) >= 50


def test_unknown_status_is_refused_before_running():
    bad = {"steps": [{"wait_until": {"case": "1", "status": "CLOSED"}}]}
    with pytest.raises(RunbookFailed, match="not a published case status"):
        validate(bad, Contract.pinned())


def test_drift_is_reported_by_name():
    pinned = Contract.pinned()
    live = copy.deepcopy(pinned.spec)
    live["info"]["version"] = "2.0.0"
    del live["paths"]["/api/seed"]
    live["components"]["schemas"]["Status"]["enum"].append("ARCHIVED")
    changes = pinned.drift(live)
    assert "version 1.0.0 -> 2.0.0" in changes
    assert "path removed: /api/seed" in changes
    assert "schema changed: Status" in changes
    with pytest.raises(ContractDrift):
        pinned.check(live)
    assert pinned.drift(pinned.spec) == []
