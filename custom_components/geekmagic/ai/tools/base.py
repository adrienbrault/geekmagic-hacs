"""What every GeekMagic tool shares: the admin check, MCP hints, the result type."""

from __future__ import annotations

from typing import Any, ClassVar

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import llm

from ...const import DOMAIN


async def _is_admin(hass: HomeAssistant, llm_context: llm.LLMContext) -> bool:
    context = llm_context.context
    if context is None or not context.user_id:
        return False
    user = await hass.auth.async_get_user(context.user_id)
    return user is not None and user.is_admin


def _result(data: dict[str, Any]) -> Any:
    """A ``ToolResult`` where the core has it; a bare dict is deprecated there."""
    cls = getattr(llm, "ToolResult", None)
    return cls(data=data) if cls is not None else data


class GeekMagicTool(llm.Tool):
    """Base for the GeekMagic tools: admin check, store access, result type."""

    integration = DOMAIN
    # MCP hints (``llm.ToolAnnotations``), over core's cautious defaults:
    # writes, may change or drop what is there (``destructive``, rather
    # than only adding), and repeating a call may do more. None of the
    # tools reach outside Home Assistant.
    hints: ClassVar[dict[str, bool]] = {}

    def __init__(self) -> None:
        """Set the MCP hints where the core supports them."""
        if (annotations := getattr(llm, "ToolAnnotations", None)) is not None:
            self.annotations = annotations(**{"open_world": False} | self.hints)

    async def async_call(
        self, hass: HomeAssistant, tool_input: llm.ToolInput, llm_context: llm.LLMContext
    ) -> Any:
        """Check the caller is an admin, then run the tool."""
        if not await _is_admin(hass, llm_context):
            raise HomeAssistantError("GeekMagic tools need a Home Assistant administrator")
        return _result(await self._async_run(hass, tool_input.tool_args))

    async def _async_run(self, hass: HomeAssistant, args: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError


class ReadOnlyTool(GeekMagicTool):
    hints: ClassVar[dict[str, bool]] = {"read_only": True, "destructive": False, "idempotent": True}
