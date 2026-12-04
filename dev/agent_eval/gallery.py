"""``agent-runs/index.html``: every run, newest first, to review in a browser."""

from __future__ import annotations

import html
from typing import TYPE_CHECKING

from .runs import RUNS

if TYPE_CHECKING:
    from pathlib import Path


GALLERY = "index.html"
_GALLERY_CSS = """
body { font: 14px system-ui; background: #111; color: #ddd; margin: 24px; }
section { border-top: 1px solid #333; padding: 12px 0; }
h2 { font-size: 16px; margin: 0 0 4px; } .ok { color: #5c5; } .failed { color: #e66; }
.meta { color: #999; margin: 0 0 8px; } h3 { font-size: 13px; color: #aaa; margin: 10px 0 4px; }
.frames { display: flex; flex-wrap: wrap; gap: 10px; align-items: flex-start; }
figure { margin: 0; } figcaption { color: #888; font-size: 12px; text-align: center; }
img { height: 240px; border-radius: 8px; } img.sheet { height: 244px; }
pre { white-space: pre-wrap; background: #1a1a1a; padding: 12px; border-radius: 6px;
      max-width: 1000px; }
"""


def _band(title: str, figures: str) -> str:
    return f"<h3>{title}</h3><div class='frames'>{figures}</div>" if figures else ""


def write_gallery() -> None:
    """``agent-runs/index.html``: every run, newest first, with what it left and saw.

    Opened from disk: images are the runs' own files, by relative path.
    """
    index = RUNS / "index.tsv"
    rows = [line.split("\t") for line in index.read_text().splitlines() if line.strip()]
    sections = []
    for row in reversed(rows):
        name, scenario, model, passed, failed, turns, cost, seconds = row[:8]
        calls, chars = [*row[8:10], "?", "?"][:2]
        run = RUNS / name

        def figures(paths: list[Path], run_name: str = name) -> str:
            return "".join(
                f"<figure><img class='{'sheet' if 'frames' in p.stem else 'still'}' "
                f"src='{run_name}/{p.relative_to(RUNS / run_name)}' loading='lazy'>"
                f"<figcaption>{html.escape(p.stem)}</figcaption></figure>"
                for p in paths
            )

        final = sorted(run.glob("final-*.png"))
        seen = sorted((run / "seen").glob("*.png")) if (run / "seen").is_dir() else []
        report = (run / "report.md").read_text() if (run / "report.md").exists() else ""
        status = "ok" if failed == "0" else "failed"
        sections.append(
            f"<section><h2>{html.escape(name)} <span class='{status}'>{passed} passed, "
            f"{failed} failed</span></h2><p class='meta'>{html.escape(scenario)} · "
            f"{html.escape(model)} · {turns} turns · {calls} tool calls · {chars} characters "
            f"of GeekMagic output · ${cost} · {seconds}s</p>"
            + _band("What it left", figures(final))
            + _band("What it looked at", figures(seen))
            + f"<details><summary>report</summary><pre>{html.escape(report)}</pre></details>"
            "</section>"
        )
    (RUNS / GALLERY).write_text(
        "<!doctype html><meta charset='utf-8'><title>GeekMagic agent evals</title>"
        f"<style>{_GALLERY_CSS}</style><h1>GeekMagic agent evals, newest first</h1>"
        + "".join(sections)
    )
