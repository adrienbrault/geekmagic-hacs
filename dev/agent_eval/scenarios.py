"""The scenarios: the views each task makes, and the checks they must pass.

A scenario is a prompt in ``agent_evals/<name>.md`` plus its entry here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .checks.per_scenario import check_animated, check_desk, check_home, check_html

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from bootstrap import HA
    from mcp_client import MCP

    from .checks import Checks, Views
    from .transcript import Transcript


@dataclass(frozen=True)
class Scenario:
    """A task (``agent_evals/<name>.md``): the views it makes and what they must hold."""

    views: tuple[str, ...]
    checks: Callable[[HA, MCP, Views, Transcript, Checks], Awaitable[None]]
    show: str | None = None  # the view the display must show (default: the first)
    appended: bool = False  # the views must come after the display's own, in order


SCENARIOS = {
    "desk": Scenario(("Desk",), check_desk),
    "html": Scenario(("Desk HTML",), check_html),
    "home": Scenario(("Home: Now", "Home: Security", "Home: Climate"), check_home, appended=True),
    "animated": Scenario(("Weather Live",), check_animated, appended=True),
}
