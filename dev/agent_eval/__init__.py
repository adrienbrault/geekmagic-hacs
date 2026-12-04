"""Judge an AI agent's GeekMagic task over MCP by what it leaves behind.

``scripts/dev-ha agent-eval [scenario ...]`` runs each scenario in three
steps; this package (``python -m agent_eval``) is the first and the last:

1. ``prepare``: drop the views an earlier kept run left under the
   scenario's view name, note the views and displays, and expose every AI
   tool on the MCP Server.
2. (dev-ha) A headless Claude Code agent gets the scenario's prompt
   (``agent_evals/<scenario>.md``) and only two MCP servers: the dev HA's
   and ``screen_mcp.py`` to look at renders. No built-in tools (no shell,
   no files), no user settings, hooks, CLAUDE.md or memory.
3. ``check``: deterministic checks on the state the agent left (its views,
   the widgets and entities, the display, that nothing else changed) and on
   its transcript (it looked at each view's last version), then everything
   is put back unless ``--keep``. ``report.md`` lands in the run's folder
   with the transcript, every frame the agent looked at (``seen/``) and the
   final render of each view (``final-*.png``), a line goes to
   ``agent-runs/index.tsv`` to compare runs, and ``agent-runs/index.html``
   shows every run, newest first, to review in a browser.

Scenarios (``scenarios.SCENARIOS``): ``desk`` (ready-made widgets),
``html`` (custom HTML), ``home`` (three views of many entity kinds, tested
against unlocked locks and unavailable sensors), ``animated`` (an
ambitious animated scene that has to fit the display's upload).

An agent's path differs from run to run; the checks judge only the outcome
a competent run must reach, so they hold for any good run.

The modules: ``__main__`` (the two steps), ``scenarios``, ``transcript``
(the agent's tool calls), ``checks/`` (what every scenario asks, the
final renders, each scenario's own checks), ``report`` (the run's
numbers), ``runs`` (a run's folder and ``index.tsv``) and ``gallery``
(``index.html``).
"""
