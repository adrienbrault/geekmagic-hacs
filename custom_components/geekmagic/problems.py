"""What is wrong with each cell of a view, for agents and for people.

One collector for both readers: the AI tools' report (``ai/report.py``,
``ai/render.py``) and the panel editor's warnings
(``geekmagic/preview/render`` with ``problems``). Two halves:

- ``view_problems``: what is known before rendering, from the stored
  widgets and the entities' states: an empty slot, a widget type that
  doesn't exist, options it can't use, an HTML template that doesn't parse
  or uses names that don't exist here, an entity that doesn't exist, is
  unavailable, or isn't a number where the widget draws one.
- ``render_checked``: the still, with what the render found: a widget
  whose ``render_html`` raised, what a widget reported in
  ``ctx.extra["problems"]`` (an HTML template's error), and text an HTML
  cell cuts off (``cellcheck``).

Each ``Problem`` has a ``kind``, the fields that kind carries, and a
``message``: the one line the AI tools give agents. The panel phrases each
kind for a person (``frontend/src/preview-problems.ts``) and falls back to
the message for a kind it doesn't know.

HA-free: states are anything with ``state`` and ``attributes``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Protocol

from .cellcheck import cell_warnings
from .htmldoc import TEXT_FIT_MIN_PX
from .view import render_still
from .widgets import WIDGET_TYPE_SCHEMAS, build_widget, stored_slot
from .widgets.base import BrokenWidget
from .widgets.html import template_syntax_error, template_unknown_names

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from PIL import Image

    from .layouts.base import Layout
    from .renderer import Renderer
    from .widgets.base import Widget
    from .widgets.state import WidgetState


class EntityState(Protocol):
    """An entity's state as ``hass.states.get`` (or a stand-in) returns it."""

    @property
    def state(self) -> str: ...

    @property
    def attributes(self) -> Mapping[str, Any]: ...


# Widgets that draw their entity's state as a number: on "off" they show no value
NUMERIC_WIDGETS = frozenset({"gauge", "candlestick", "progress"})
_ABSENT = ("unavailable", "unknown")

# What each cellcheck warning means on the display, and its kind here
_TEXT_KINDS = {
    "overflow": ("text_overflow", "runs past the side of the cell"),
    "cut": ("text_cut", "is cut off by the top or bottom of the cell"),
    "ellipsis": (
        "text_ellipsis",
        f'doesn\'t fit even at {TEXT_FIT_MIN_PX}px and is cut with "…"',
    ),
}


@dataclass(frozen=True)
class Problem:
    """One thing wrong with one cell.

    ``kind`` says what (the panel phrases each for a person), ``data`` the
    fields that kind carries, ``message`` the line agents read.
    """

    kind: str
    message: str
    data: dict[str, Any] = field(default_factory=dict)

    def as_dict(self, slot: int) -> dict[str, Any]:
        """The problem as the panel gets it."""
        return {"slot": slot, "kind": self.kind, "message": self.message, **self.data}


def is_number(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _as_number(value: Any) -> float | None:
    if is_number(value):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None


def is_numeric(state: EntityState) -> bool:
    """Whether an entity reads as a number (or is one that does, unavailable now)."""
    if _as_number(state.state) is not None:
        return True
    return state.state in _ABSENT and bool(
        state.attributes.get("unit_of_measurement") or state.attributes.get("state_class")
    )


def _stored_option_problems(widget_type: str, options: Any) -> list[Problem]:
    """Stored options a widget can't use: unknown ones, values it doesn't take.

    As lenient as the widgets themselves: a blank value is unset, and rows
    (status lists, progress items, thresholds) may keep their older shapes.
    A number must be one (a gauge fails on ``"40"``).
    """
    if not isinstance(options, dict):
        return []
    schema = WIDGET_TYPE_SCHEMAS.get(widget_type) or {}
    specs = {spec["key"]: spec for spec in schema.get("options", [])}
    problems = []
    for key, value in options.items():
        spec = specs.get(key)
        where = f"options.{key}"
        if spec is None:
            problems.append(
                Problem(
                    "unknown_option", f"{where}: not an option of {widget_type}", {"option": key}
                )
            )
        elif value is None or value == "":
            continue
        elif spec["type"] == "select" and value not in spec.get("options", []):
            accepted = spec.get("options")
            problems.append(
                Problem(
                    "option_value",
                    f"{where}: {value!r} is not one of {accepted}",
                    {"option": key, "value": value, "accepted": accepted},
                )
            )
        elif spec["type"] == "number":
            if not is_number(value):
                problems.append(
                    Problem(
                        "option_not_number",
                        f"{where}: {value!r} is not a number",
                        {"option": key, "value": value},
                    )
                )
            elif not spec.get("min", value) <= value <= spec.get("max", value):
                low, high = spec.get("min"), spec.get("max")
                problems.append(
                    Problem(
                        "option_out_of_range",
                        f"{where}: {value!r} is outside {low} to {high}",
                        {"option": key, "value": value, "min": low, "max": high},
                    )
                )
    return problems


def _template_problems(source: str) -> list[Problem]:
    """A template that doesn't parse, or uses names that don't exist here."""
    if (syntax := template_syntax_error(source)) is not None:
        return [Problem("template_error", syntax)]
    if names := template_unknown_names(source):
        message = (
            f"the template uses names that don't exist here: {', '.join(names)} "
            "(see the html widget's template reference in the catalog)"
        )
        return [Problem("template_names", message, {"names": names})]
    return []


def widget_problems(
    config: Mapping[str, Any],
    widget: Widget,
    get_state: Callable[[str], EntityState | None],
) -> list[Problem]:
    """What is wrong with a placed widget, short of rendering it."""
    widget_type = config.get("type")
    options = config.get("options") or {}
    problems = _stored_option_problems(str(widget_type), options)
    if widget_type == "html":
        source = options.get("html") if isinstance(options, dict) else None
        if not isinstance(source, str) or not source.strip():
            problems.append(
                Problem("html_empty", "options.html is empty: the cell says No HTML configured")
            )
        else:
            problems.extend(_template_problems(source))
            if "@keyframes" in source and not options.get("animate"):
                problems.append(
                    Problem(
                        "keyframes_still",
                        "the template has @keyframes but options.animate is off: it shows a still",
                    )
                )
    for entity_id in widget.get_entities():
        state = get_state(entity_id)
        if state is None:
            problems.append(
                Problem("entity_missing", f"{entity_id} does not exist", {"entity_id": entity_id})
            )
        elif state.state in _ABSENT:
            problems.append(
                Problem(
                    "entity_unavailable",
                    f"{entity_id} is {state.state}",
                    {"entity_id": entity_id, "state": state.state},
                )
            )
        elif (
            widget_type in NUMERIC_WIDGETS
            and entity_id == config.get("entity_id")
            and not is_numeric(state)
        ):
            problems.append(
                Problem(
                    "not_numeric",
                    f"{entity_id} is {state.state!r}, not a number: a {widget_type} shows no value",
                    {"entity_id": entity_id, "state": state.state, "widget": widget_type},
                )
            )
    return problems


def slot_problems(
    config: Mapping[str, Any] | None, get_state: Callable[[str], EntityState | None]
) -> list[Problem]:
    """What is wrong with the widget stored in a slot (None: the slot is empty)."""
    if config is None:
        return [Problem("empty", "empty")]
    widget = build_widget(config)
    if widget is None:
        widget_type = config.get("type")
        return [
            Problem(
                "unknown_type",
                f"unknown widget type {widget_type!r}: not shown",
                {"type": widget_type},
            )
        ]
    if isinstance(widget, BrokenWidget):
        return [
            Problem("invalid_options", "the widget's options are invalid: the cell shows an error")
        ]
    return widget_problems(config, widget, get_state)


def view_problems(
    view: Mapping[str, Any],
    slot_count: int,
    get_state: Callable[[str], EntityState | None],
) -> dict[int, list[Problem]]:
    """What is known to be wrong with each of a view's ``slot_count`` slots before rendering.

    A slot holds the last widget stored for it, as ``view.build_layout``
    places them; widgets outside the slots aren't shown, so not checked.
    """
    by_slot: dict[int, Mapping[str, Any]] = {}
    for config in view.get("widgets", []):
        slot = stored_slot(config)
        if slot is not None and 0 <= slot < slot_count:
            by_slot[slot] = config
    found = {slot: slot_problems(by_slot.get(slot), get_state) for slot in range(slot_count)}
    return {slot: problems for slot, problems in found.items() if problems}


def render_checked(
    renderer: Renderer, layout: Layout, widget_states: dict[int, WidgetState]
) -> tuple[Image.Image, dict[int, list[Problem]]]:
    """``view.render_still``, and by slot what it found (blocking: run in the executor).

    What a widget could not draw (a ``render_html`` that raised, or what
    it reported in ``ctx.extra["problems"]``) and the text an HTML cell
    cuts off (``cellcheck``: two more layouts per HTML cell, so only for
    callers that show them), except in a cell that draws an error
    placeholder instead. Checking never changes the frame.
    """
    raised: dict[int, list[str]] = {}
    # One set of cell documents for the frame and the text check: building
    # them twice doubles the cost of a checked render, and measuring a
    # second set could disagree with the one the device got.
    cells = layout.cell_documents(widget_states, raised)
    image = render_still(renderer, layout, widget_states, raised, cells)
    found = {
        slot: [Problem("render", message) for message in messages]
        for slot, messages in raised.items()
    }
    for warning in cell_warnings(layout, widget_states, cells):
        if warning.slot in raised:
            # The cell draws its error placeholder, not the widget: that
            # placeholder's own text is not the author's to fit
            continue
        kind, where = _TEXT_KINDS[warning.kind]
        px = warning.past_px or (0,) * len(warning.items)
        texts = ", ".join(
            f'"{text}" by {past}px' if past else f'"{text}"'
            for text, past in zip(warning.items, px, strict=True)
        )
        data: dict[str, Any] = {"texts": list(warning.items)}
        if warning.past_px:
            data["px"] = list(warning.past_px)
        found.setdefault(warning.slot, []).append(Problem(kind, f"text {where}: {texts}", data))
    return image, found


def merge(*sources: Mapping[int, list[Problem]]) -> dict[int, list[Problem]]:
    """Problems by slot from several checks, each once.

    A template's syntax error is found before rendering and again by it,
    in the same words: the first one stays.
    """
    merged: dict[int, dict[str, Problem]] = {}
    for source in sources:
        for slot, problems in source.items():
            kept = merged.setdefault(slot, {})
            for problem in problems:
                kept.setdefault(problem.message, problem)
    return {slot: list(kept.values()) for slot, kept in sorted(merged.items()) if kept}
