"""LLM platform: the GeekMagic tools in Home Assistant's own admin API.

Home Assistant 2026.11 and later collect integration tools through this
platform into the built-in "Home Assistant" API (admin-only), which the
MCP Server and Assist offer like any other. Earlier cores have no AI
tools: 2026.8-2026.10 load the platform but have no such API. It must
still import on every core: tools (and ``tests/test_engine_probe.py``)
import every module of the package.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import llm

from .const import DOMAIN
from .llm_api import API_PROMPT, core_has_home_assistant_api, make_tools

try:
    from homeassistant.components.llm import LLMTools  # ty: ignore[import-not-found]
except ImportError:  # before 2026.8: no llm integration, never loaded as a platform
    LLMTools = None

if TYPE_CHECKING:
    from homeassistant.helpers.llm import LLMContext


@callback
def async_get_tools(hass: HomeAssistant, llm_context: LLMContext, api_id: str) -> Any:
    """The GeekMagic tools, for the "Home Assistant" API only.

    Not for Assist: its scope is the entities a user exposed, and these
    tools configure the integration.
    """
    if (
        LLMTools is None
        or not core_has_home_assistant_api()
        or "store" not in hass.data.get(DOMAIN, {})
    ):
        return None
    if api_id != getattr(llm, "LLM_API_HOME_ASSISTANT", None):
        return None
    return LLMTools(tools=make_tools(), prompt=API_PROMPT)
