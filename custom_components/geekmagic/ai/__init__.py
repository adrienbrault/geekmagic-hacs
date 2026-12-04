"""GeekMagic view editing as LLM tools.

Tools an AI agent uses to build and edit views, the same thing the panel
does. They are part of Home Assistant's built-in "Home Assistant" LLM API
(2026.11+), which manages Home Assistant itself and is admin-only: the
``llm`` platform (``llm.py``) adds them to it. MCP clients (Claude,
ChatGPT... through Home Assistant's MCP Server integration) and Assist
with an LLM conversation agent get them from there.

The tools go through the same store and coordinators as the panel's
websocket commands, and are admin-only like them. Each declares MCP hints
(read-only, destructive...): the MCP Server's read-only mode (2026.12+)
keeps the ones that change nothing.

Writes are validated against the widget ``SCHEMA``s before they are
saved, and every error says what was wrong and what is accepted, so a
model can correct itself instead of saving a view that renders blank.

Models cannot see the screen through either channel (tool results are
text), so ``geekmagic__render_view`` returns a short-lived link to the
rendered PNG (for clients that can fetch it) and a per-slot report of
what each cell shows and what is wrong with it (for those that can't).

The package: ``tools`` (the tools, by what they work on), ``validation``
(checking writes), ``drafts`` (unsaved changes and stand-in values),
``report`` (what a model reads instead of the screen), ``render`` (the
render and its links), ``lookup`` (views, displays, saving) and
``prompt``. This module is what ``llm.py`` and setup use.
"""

from __future__ import annotations

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import llm

from .prompt import API_PROMPT
from .render import DATA_RENDER_VIEW, RenderImageView
from .tools import TOOLS

__all__ = [
    "API_PROMPT",
    "async_setup_render_view",
    "core_has_home_assistant_api",
    "make_tools",
]


def core_has_home_assistant_api() -> bool:
    """Whether this core's built-in "Home Assistant" API takes integration tools."""
    return hasattr(llm, "LLM_API_HOME_ASSISTANT")


def make_tools() -> list[llm.Tool]:
    """A fresh instance of every GeekMagic tool."""
    return [tool() for tool in TOOLS]


@callback
def async_setup_render_view(hass: HomeAssistant) -> None:
    """Serve ``geekmagic__render_view``'s images (once per process).

    At setup: aiohttp freezes its router once Home Assistant's web server
    runs, so it can't wait for the first render. Only where the tools are
    offered (``llm.py``).
    """
    if (
        core_has_home_assistant_api()
        and hass.http is not None
        and not hass.data.get(DATA_RENDER_VIEW)
    ):
        hass.http.register_view(RenderImageView())
        hass.data[DATA_RENDER_VIEW] = True
