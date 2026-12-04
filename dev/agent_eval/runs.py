"""A run's folder under ``agent-runs/``, and the index line each run adds.

``before.json`` is what ``prepare`` saw (``check`` puts it back),
``report.md`` what ``check`` found; ``index.tsv`` has one line per run.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import TYPE_CHECKING, Any

from mcp_client import Snapshot

if TYPE_CHECKING:
    from bootstrap import Json


RUNS = Path("/state/agent-runs")


def save_before(run: Path, snapshot: Snapshot, options: Json) -> None:
    run.mkdir(parents=True, exist_ok=True)
    (run / "before.json").write_text(json.dumps({**asdict(snapshot), "mcp_options": options}))


def load_before(run: Path) -> tuple[Snapshot, Json]:
    saved = json.loads((run / "before.json").read_text())
    options = saved.pop("mcp_options")
    return Snapshot(**saved), options


def save_report(run: Path, report: str, row: tuple[Any, ...]) -> None:
    (run / "report.md").write_text(report)
    with (RUNS / "index.tsv").open("a") as index:
        index.write("\t".join(str(x) for x in row) + "\n")
