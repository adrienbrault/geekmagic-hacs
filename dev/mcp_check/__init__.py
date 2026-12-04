"""Check the GeekMagic AI tools over Home Assistant's MCP Server.

``scripts/dev-ha mcp-check`` runs it against the dev HA, as an MCP client
(Claude, ChatGPT, ...) would use it; CI's end-to-end job runs it on the
current stable Home Assistant. Every check is deterministic: the listing
and its hints, the read-only mode, an editing session with good and bad
calls, the render link, and the log. The views and displays are put back
as they were, and the MCP Server's options too.

Needs Home Assistant 2026.11+ (the tools join core's "Home Assistant" API
there); on an older core it says so and passes.

One ordered run, later stages using what earlier ones built: ``__main__``
lists the stages, one module each (``listing``, ``read_only``,
``editing``, ``agents``, ``log``), each a ``run(ctx)`` over the shared
``context.Context``. ``checks`` reports each check, ``render_links``
checks and fetches the render links.
"""
