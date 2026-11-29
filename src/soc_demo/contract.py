"""The app's published contract, pinned.

contract/openapi.json is a copy of temporal-soc-agents' contracts/openapi.json. Before a run the
director fetches the live app's /openapi.json and compares: any difference is drift, and the run
stops with a list of what changed. Re-pin on purpose with `soc-demo pin` after reading the diff.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PINNED = Path(__file__).resolve().parents[2] / "contract" / "openapi.json"


class ContractDrift(RuntimeError):
    """The live app does not serve the contract this harness was written against."""


@dataclass
class Contract:
    spec: dict[str, Any]

    @classmethod
    def pinned(cls, path: Path = PINNED) -> Contract:
        return cls(json.loads(path.read_text()))

    @property
    def version(self) -> str:
        return str(self.spec["info"]["version"])

    @property
    def statuses(self) -> list[str]:
        """The case Status enum, as published."""
        return list(self.spec["components"]["schemas"]["Status"]["enum"])

    def has(self, method: str, path: str) -> bool:
        return method.lower() in self.spec["paths"].get(path, {})

    def drift(self, live: dict[str, Any]) -> list[str]:
        """Human-readable differences between this (pinned) contract and the live one."""
        changes = []
        if live["info"]["version"] != self.version:
            changes.append(f"version {self.version} -> {live['info']['version']}")
        for section, label in (("paths", "path"), ("components.schemas", "schema")):
            mine, theirs = _at(self.spec, section), _at(live, section)
            for name in sorted(mine.keys() | theirs.keys()):
                if name not in theirs:
                    changes.append(f"{label} removed: {name}")
                elif name not in mine:
                    changes.append(f"{label} added: {name}")
                elif mine[name] != theirs[name]:
                    changes.append(f"{label} changed: {name}")
        return changes

    def check(self, live: dict[str, Any]) -> None:
        if changes := self.drift(live):
            raise ContractDrift(
                "the app's API is not the pinned contract:\n  "
                + "\n  ".join(changes)
                + "\nIf the change is intended, update the runbook and run `soc-demo pin`."
            )


def _at(spec: dict[str, Any], dotted: str) -> dict[str, Any]:
    for key in dotted.split("."):
        spec = spec.get(key, {})
    return spec
