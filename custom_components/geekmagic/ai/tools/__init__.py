"""The GeekMagic tools, in the order they are offered to agents."""

from __future__ import annotations

from .base import GeekMagicTool
from .catalog import GetCatalogTool
from .displays import AssignViewsTool, SetViewOverridesTool, ShowViewTool
from .entities import FindEntitiesTool
from .preview import EvalTemplateTool, RenderViewTool
from .views import CreateViewTool, DeleteViewTool, DuplicateViewTool, GetViewsTool, UpdateViewTool
from .widgets import ClearWidgetTool, EditWidgetTool, SetWidgetTool

TOOLS: list[type[GeekMagicTool]] = [
    GetCatalogTool,
    GetViewsTool,
    FindEntitiesTool,
    RenderViewTool,
    EvalTemplateTool,
    CreateViewTool,
    DuplicateViewTool,
    UpdateViewTool,
    SetWidgetTool,
    EditWidgetTool,
    ClearWidgetTool,
    DeleteViewTool,
    AssignViewsTool,
    SetViewOverridesTool,
    ShowViewTool,
]
