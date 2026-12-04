"""How a check is reported: printed as it runs, counted, refusals checked."""

from __future__ import annotations

from typing import Any

from mcp_client import ToolError


class Checks:
    """Prints each check as it runs; fails the run if any failed."""

    def __init__(self) -> None:
        self.failed: list[str] = []
        self.passed = 0

    def section(self, title: str) -> None:
        print(f"\n{title}", flush=True)

    def __call__(self, ok: Any, what: str, detail: Any = None) -> bool:
        if ok:
            self.passed += 1
            print(f"  ok    {what}", flush=True)
        else:
            self.failed.append(what)
            suffix = f"\n        {detail}" if detail is not None else ""
            print(f"  FAIL  {what}{suffix}", flush=True)
        return bool(ok)

    async def raises(self, call: Any, what: str, *expected: str) -> str:
        """Check that ``call`` is refused, with every ``expected`` text in the error."""
        try:
            result = await call
        except ToolError as err:
            text = str(err)
            missing = [e for e in expected if e not in text]
            self(not missing, what, f"error lacks {missing}: {text[:300]}" if missing else None)
            return text
        self(False, what, f"not refused: {str(result)[:200]}")
        return ""
