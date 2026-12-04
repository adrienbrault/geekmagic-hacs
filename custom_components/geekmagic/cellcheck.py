"""Text in user-written HTML widgets that the cell cuts off.

A problem a template author can't see coming, because the data changes
after the template is written: a template sized for "21.5°C" meets
"unavailable" or a long friendly name, and the text runs past the cell.
Found by laying the cell out once more with every run of text wrapped in
an ``inline-block`` probe (a block's box keeps the block's width, and an
inline span reports no box, but an inline-block reports the text's real
extent), then reading the probes' boxes with ``Template.boxes()``. Text
past a side is reported, and past the top or bottom; what an element
clips on purpose (``overflow: hidden``, ``text-overflow``) is measured
only where it shows, so a deliberate ellipsis is no false alarm.

HTML widget text shrinks to fit by default (``TEXT_FIT_STYLE``), so it
rarely runs past a side any more: too long, it ends in "…" at 10px. That
cut is reported too (``text_cut_at_minimum``), from a second layout with
the same minimum and no "…", each probe as wide as its text there: text
wider at the minimum than the box it was fitted into is what the display
cuts. Text that only shrank is no problem.

HA-free (``view.py`` hands it a layout). Never in the device loop: it
costs two extra layout passes per HTML cell, so only ``problems.render_checked``
runs it (the AI tools' render reports and the panel editor's preview),
and the engine self-test lays out one frame with it.
"""

from __future__ import annotations

import logging
import math
import re
import threading
from dataclasses import dataclass, field
from html import unescape
from typing import TYPE_CHECKING, Any

from .engine import get_engine
from .htmldoc import TEXT_FIT_MIN_PX, font_param
from .widgets.html import TEXT_FIT_STYLE, HtmlWidget

if TYPE_CHECKING:
    from .layouts.base import Layout
    from .widgets.state import WidgetState

_LOGGER = logging.getLogger(__name__)

# Tags whose text isn't laid out as HTML text (or can't hold a span)
_OPAQUE = {"style", "script", "svg", "title", "textarea"}
_TOKEN_RE = re.compile(r"""(<!--.*?-->|<(?:[^>"']|"[^"]*"|'[^']*')*>)""", re.DOTALL)
_TAG_RE = re.compile(r"<\s*(/?)\s*([a-zA-Z][\w-]*)")
_PROBE_ID = "gm-probe-{}"
_CLIP_ID = "gm-clip-{}"
# What makes an element clip its text (the engine paints text-overflow's
# "…" since blitz-py 0.7.0), inline or in a <style> rule
_CLIPS_RE = re.compile(r"overflow(?:-x)?\s*:\s*(?:hidden|clip)|text-overflow\s*:", re.IGNORECASE)
_RULE_RE = re.compile(r"([^{}]+)\{([^{}]*)\}")
_STYLE_BLOCK_RE = re.compile(r"<style[^>]*>(.*?)</style>", re.IGNORECASE | re.DOTALL)
_ATTR_RE = re.compile(r"""\s([\w-]+)\s*=\s*("[^"]*"|'[^']*')""")
# A line box is taller than its ink (leading): how much of it may cross
# the top or bottom edge before the text reads as cut off
_LEADING_SHARE = 0.25
# Material Design Icons glyphs live in the Private Use Area: an icon is
# not text a reader can be told about
_PUA_RE = re.compile("[-\U000f0000-\U000ffffd]")
_TOLERANCE_PX = 1.0
_BEARING_SHARE = 0.06
_SNIPPET_CHARS = 32


@dataclass(frozen=True)
class CellWarning:
    """One problem in one slot, as the preview reports it."""

    slot: int
    # "overflow" (past a side), "cut" (past the top or bottom), "ellipsis"
    # (cut with "…" by the default text fitting, even at its minimum)
    kind: str
    items: tuple[str, ...]
    # How far each item runs past the cell, in px (rounded up)
    past_px: tuple[int, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {"slot": self.slot, "kind": self.kind, "items": list(self.items)}


# Elements with no closing tag: they never hold text
_VOID = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "source",
    "track",
    "wbr",
}
_PROBE_STYLE = "all: unset; display: inline-block"
# The HTML widget's default text fitting without its "…" (same minimum),
# and a probe as wide as its text at that minimum (its min-content): what
# the second layout measures. ``all: unset`` leaves custom properties
# alone, so the probe inherits ``--text-shrink``.
_FLOOR_STYLE = f"<style>:root {{ --text-shrink: {TEXT_FIT_MIN_PX}px; }}</style>"
_FLOOR_PROBE_STYLE = f"{_PROBE_STYLE}; width: min-content"


@dataclass
class _Open:
    """An element still open while scanning: its text runs and child count."""

    name: str
    texts: list[int] = field(default_factory=list)
    elements: int = 0
    tag: int = -1  # its opening tag's index in the parts
    clips: bool = False  # it clips what overflows it


def _clipping_classes(document: str) -> set[str]:
    """Classes a <style> rule makes clip their overflow."""
    classes: set[str] = set()
    for block in _STYLE_BLOCK_RE.findall(document):
        for selectors, body in _RULE_RE.findall(block):
            if not _CLIPS_RE.search(body):
                continue
            for selector in selectors.split(","):
                subject = re.split(r"[\s>+~]+", selector.strip())[-1]
                classes.update(re.findall(r"\.([\w-]+)", subject))
    return classes


def _tag_clips(tag: str, clipping: set[str]) -> bool:
    attributes = {name.lower(): value[1:-1] for name, value in _ATTR_RE.findall(tag)}
    if _CLIPS_RE.search(attributes.get("style", "")):
        return True
    return bool(clipping & set(attributes.get("class", "").split()))


def probe_text(document: str) -> tuple[str, dict[str, str]]:
    """``document`` with text that fills an element wrapped in an id'd probe.

    See ``_probe``, which also says which element clips each probe.
    """
    probed, texts, _ = _probe(document)
    return probed, texts


def _probe(
    document: str, probe_style: str = _PROBE_STYLE
) -> tuple[str, dict[str, str], dict[str, str]]:
    """``document`` with text that fills an element wrapped in an id'd probe.

    Only an element whose whole content is one run of text (``<div>23.5°C
    </div>``, ``fit()``'s span) is probed: wrapping text that sits beside
    other elements would add a child and change what ``> *``,
    ``:last-child`` and ``space-x-*`` match, moving the very layout being
    measured. The probe is ``all: unset``, so rules aimed at spans don't
    reach it, while inherited font, case and spacing still do. Returns the
    probed document, ``{probe id: text}`` and ``{probe id: the id of its
    innermost ancestor that clips it}`` (an element that hides its
    overflow gets one); text inside ``<style>``, ``<svg>`` and the like is
    left alone.
    """
    parts = [part for part in _TOKEN_RE.split(document) if part]
    clipping = _clipping_classes(document)
    wrap: list[tuple[int, int]] = []  # (text part, clipping tag part or -1)
    stack: list[_Open] = []
    opaque_depth = 0

    def close(element: _Open) -> None:
        if element.elements == 0 and len(element.texts) == 1:
            clip = next((e.tag for e in reversed([*stack, element]) if e.clips), -1)
            wrap.append((element.texts[0], clip))

    for index, part in enumerate(parts):
        if not part.startswith("<"):
            if stack and not opaque_depth and _PUA_RE.sub("", unescape(part)).strip():
                stack[-1].texts.append(index)
            continue
        if part.startswith("<!"):
            continue  # a comment or doctype
        tag = _TAG_RE.match(part)
        if tag is None:
            continue
        closing, name = tag.group(1) == "/", tag.group(2).lower()
        if name in _OPAQUE:
            if closing:
                opaque_depth = max(0, opaque_depth - 1)
            elif not part.rstrip(">").endswith("/"):
                opaque_depth += 1
            if stack and not closing:
                stack[-1].elements += 1
            continue
        if opaque_depth:
            continue
        if closing:
            # Close up to the matching element (browsers forgive the rest)
            for depth in range(len(stack) - 1, -1, -1):
                if stack[depth].name == name:
                    while len(stack) > depth:
                        close(stack.pop())
                    break
            continue
        if stack:
            stack[-1].elements += 1
        if name not in _VOID and not part.rstrip(">").endswith("/"):
            stack.append(_Open(name, tag=index, clips=_tag_clips(part, clipping)))
    while stack:
        close(stack.pop())

    texts: dict[str, str] = {}
    clips: dict[str, str] = {}
    clip_ids: dict[int, str] = {}
    for index, clip in sorted(wrap):
        probe = _PROBE_ID.format(len(texts))
        visible = _PUA_RE.sub("", unescape(parts[index]))
        texts[probe] = " ".join(visible.split())
        parts[index] = f'<span id="{probe}" style="{probe_style}">{parts[index]}</span>'
        if clip >= 0:
            if clip not in clip_ids:
                clip_ids[clip], parts[clip] = _with_id(parts[clip], len(clip_ids))
            clips[probe] = clip_ids[clip]
    return "".join(parts), texts, clips


def _with_id(tag: str, number: int) -> tuple[str, str]:
    """``tag``'s id, giving it one if it has none, and the tag."""
    for name, value in _ATTR_RE.findall(tag):
        if name.lower() == "id" and value[1:-1]:
            return value[1:-1], tag
    element_id = _CLIP_ID.format(number)
    return element_id, re.sub(r"^<\s*([\w-]+)", rf'<\1 id="{element_id}"', tag, count=1)


# One long-lived Template per cell size, refilled for every check: each
# new Template starts a native worker thread, and Stylo leaks ~34 KB per
# thread that styles a document (blitz-py docs/UPSTREAM.md), so a
# Template per check leaked on every preview and thumbnail refresh.
_HOST_ID = "gm-cellcheck-host"
_TEMPLATES: dict[tuple[int, int], Any] = {}
_TEMPLATES_LOCK = threading.Lock()
# Above the 23 cell sizes the layouts have, so a session never recreates one
_MAX_TEMPLATES = 32


def _one_stylesheet(document: str) -> str:
    """``document`` with the CSS of all its ``<style>`` blocks in the first, in order.

    ``Template.set_html`` cascades the ``<style>`` elements it inserts in
    the order of the engine's (recycled) node ids, not in document order,
    so two rules of equal specificity in different blocks (a template
    overriding the kit's ``.cell``, or ``--text-shrink`` at ``:root``)
    could swap and the cell lay out unlike the display. One sheet keeps
    document order; the other blocks stay, emptied, so ``:nth-child`` and
    the like match the same elements.
    """
    blocks = list(_STYLE_BLOCK_RE.finditer(document))
    if len(blocks) < 2:
        return document
    css = "\n".join(block.group(1) for block in blocks)
    parts: list[str] = []
    end = 0
    for index, block in enumerate(blocks):
        start, stop = block.span(1)
        parts += [document[end:start], css if index == 0 else ""]
        end = stop
    return "".join(parts) + document[end:]


def _layout_boxes(document: str, width: int, height: int) -> dict[str, tuple]:
    """``Template.boxes()`` for ``document`` laid out in a ``width`` x ``height`` cell."""
    engine = get_engine()
    if engine is None:
        return {}
    with _TEMPLATES_LOCK:
        template = _TEMPLATES.get((width, height))
        if template is None:
            if len(_TEMPLATES) >= _MAX_TEMPLATES:
                _TEMPLATES.clear()
            template = engine.Template(
                f'<body id="{_HOST_ID}"></body>',
                width=width,
                height=height,
                fonts=font_param(),
            )
            _TEMPLATES[(width, height)] = template
        template.set_html(_HOST_ID, _one_stylesheet(document))
        return template.boxes()


def text_overflow(document: str, width: int, height: int) -> list[str]:
    """The texts of ``document`` that run past the sides of a ``width`` x ``height`` cell."""
    return [text for text, _ in text_overflow_px(document, width, height)]


def text_overflow_px(document: str, width: int, height: int) -> list[tuple[str, int]]:
    """``text_overflow``, each text with how far it runs past the cell, in px."""
    return [
        (text, px) for text, px, edge in text_past_edges(document, width, height) if edge == "side"
    ]


@dataclass(frozen=True)
class _Shown:
    """A cell laid out as the display shows it, its texts probed."""

    texts: dict[str, str]  # probe id: text
    clips: dict[str, str]  # probe id: the id of the element that clips it
    boxes: dict[str, tuple]


def _shown(document: str, width: int, height: int) -> _Shown:
    probed, texts, clips = _probe(document)
    boxes = _layout_boxes(probed, width, height) if texts else {}
    return _Shown(texts, clips, boxes)


def _snippet(text: str) -> str:
    return text if len(text) <= _SNIPPET_CHARS else text[: _SNIPPET_CHARS - 1] + "…"


def text_past_edges(document: str, width: int, height: int) -> list[tuple[str, int, str]]:
    """Texts the cell cuts: ``(text, px past the edge, "side" | "top" | "bottom")``.

    What an element clips (``overflow: hidden``, ``text-overflow``) is
    measured as it shows: only the part of the text inside that element.
    """
    return _past_edges(_shown(document, width, height), width, height)


def _past_edges(shown: _Shown, width: int, height: int) -> list[tuple[str, int, str]]:
    texts, clips, boxes = shown.texts, shown.clips, shown.boxes
    found: dict[tuple[str, str], int] = {}
    for probe, text in texts.items():
        x, y, w, h = boxes.get(probe, (0.0, 0.0, 0.0, 0.0))
        line = h
        if (clip := clips.get(probe)) and (box := boxes.get(clip)):
            cx, cy, cw, ch = box
            x, y, right, bottom = max(x, cx), max(y, cy), min(x + w, cx + cw), min(y + h, cy + ch)
            w, h = right - x, bottom - y
        if w <= 0 or h <= 0 or y >= height or y + h <= 0:
            continue  # not displayed, clipped away, or a row off the top or bottom
        snippet = _snippet(text)
        # The box is the text's advance, wider than its ink by the glyphs'
        # side bearings, which grow with the type
        slack = _TOLERANCE_PX + _BEARING_SHARE * line
        if x < -slack or x + w > width + slack:
            past = math.ceil(max(-x, x + w - width))
            found[snippet, "side"] = max(past, found.get((snippet, "side"), 0))
        leading = _TOLERANCE_PX + _LEADING_SHARE * line
        if y + h > height + leading:
            found[snippet, "bottom"] = math.ceil(y + h - height)
        elif y < -leading:
            found[snippet, "top"] = math.ceil(-y)
    return [(text, px, edge) for (text, edge), px in found.items()]


def text_cut_at_minimum(document: str, width: int, height: int) -> list[str]:
    """Texts the HTML widget's default fitting cuts with "…": too wide even at 10px.

    Only the default's cut counts: a cell without it (a built-in widget),
    text an element clips, and a template's own ``--text-shrink`` with
    ``ellipsis`` are deliberate. A template that turns fitting off
    (``--text-shrink: none``) overflows instead, which ``text_past_edges``
    reports.
    """
    return _cut_at_minimum(document, _shown(document, width, height), width, height)


def _cut_at_minimum(document: str, shown: _Shown, width: int, height: int) -> list[str]:
    if TEXT_FIT_STYLE not in document or not shown.texts:
        return []
    # The probes get the same ids in the same order: only a <style>
    # changed, and _probe leaves style contents alone
    probed, _, _ = _probe(
        document.replace(TEXT_FIT_STYLE, _FLOOR_STYLE, 1), probe_style=_FLOOR_PROBE_STYLE
    )
    at_minimum = _layout_boxes(probed, width, height)
    cut: list[str] = []
    for probe, text in shown.texts.items():
        if probe in shown.clips:
            continue
        _, _, fitted, line = shown.boxes.get(probe, (0.0, 0.0, 0.0, 0.0))
        if line <= 0:
            continue  # not displayed (a box squeezed to no width still is: all cut)
        # The engine's own test (natural width x minimum scale against the
        # box it has), on whole-pixel boxes. Text that turned fitting off
        # is as wide in both layouts
        if at_minimum.get(probe, (0.0, 0.0, 0.0, 0.0))[2] > fitted + 0.5:
            cut.append(_snippet(text))
    return list(dict.fromkeys(cut))


def cell_warnings(layout: Layout, widget_states: dict[int, WidgetState]) -> list[CellWarning]:
    """Warnings for the layout's HTML widget cells (blocking: run in the executor).

    Lays out the very documents the frame renders (``Layout.cell_documents``),
    so what is measured is what the device shows. Never raises: a failure
    costs the warnings, never the preview.
    """
    if not any(isinstance(slot.widget, HtmlWidget) for slot in layout.slots):
        return []  # nothing to check: skip re-rendering the other widgets
    try:
        return _cell_warnings(layout, widget_states)
    except Exception:
        _LOGGER.debug("Cell checks failed", exc_info=True)
        return []


def _cell_warnings(layout: Layout, widget_states: dict[int, WidgetState]) -> list[CellWarning]:
    warnings: list[CellWarning] = []
    for slot, document, _ in layout.cell_documents(widget_states):
        widget = slot.widget
        if not isinstance(widget, HtmlWidget):
            continue
        x1, y1, x2, y2 = slot.rect
        width, height = x2 - x1, y2 - y1
        try:
            shown = _shown(document, width, height)
            cut = _past_edges(shown, width, height)
            at_minimum = _cut_at_minimum(document, shown, width, height)
        except Exception:  # pragma: no cover - engine failure: no warning, still a preview
            _LOGGER.debug("Overflow check failed for slot %s", slot.index, exc_info=True)
            cut, at_minimum = [], []
        for kind, edges in (("overflow", ("side",)), ("cut", ("top", "bottom"))):
            if found := [(text, px) for text, px, edge in cut if edge in edges]:
                texts, past = zip(*found, strict=True)
                warnings.append(CellWarning(slot.index, kind, texts, past))
        if at_minimum:
            warnings.append(CellWarning(slot.index, "ellipsis", tuple(at_minimum)))
    return warnings
