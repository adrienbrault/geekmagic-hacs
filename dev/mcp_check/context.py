"""What the stages share: the clients, the MCP Server's options, what one leaves the next."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from bootstrap import HA, Json
    from mcp_client import MCP

    from .checks import Checks


@dataclass
class Context:
    """The run's state, handed to every stage's ``run``."""

    ha: HA
    mcp: MCP
    check: Checks
    entry_id: str  # the MCP Server's config entry
    options: Json  # its options before the run, put back after it
    started: float  # when the stages started: the log is read from then
    display: Json = field(default_factory=dict)  # the editing session's display
    name: str = ""  # the editing session's view name, which agents builds on
