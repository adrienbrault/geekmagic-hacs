"""The deterministic checks, and what they write their results to.

``views`` (what every scenario asks), ``renders`` (the final renders and
the log), ``per_scenario`` (each scenario's own checks).
"""

from __future__ import annotations

from typing import Any

from bootstrap import Json


class Checks:
    def __init__(self) -> None:
        self.lines: list[str] = []
        self.failed = 0
        self.passed = 0

    def __call__(self, ok: Any, what: str, detail: Any = None) -> bool:
        if ok:
            self.passed += 1
            self.lines.append(f"- ok: {what}")
        else:
            self.failed += 1
            self.lines.append(
                f"- **FAIL**: {what}" + (f" ({detail})" if detail is not None else "")
            )
        return bool(ok)


Views = dict[str, Json]  # the scenario's views the agent made, by name
