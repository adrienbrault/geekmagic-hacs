# AI agents

An AI agent can build and edit your views for you: "make a view with the
living room temperature as a ring and the time below it, and put it on the
desk display". It uses the same views the panel edits, so you can open
anything it made in the panel and keep going by hand.

It needs **Home Assistant 2026.11 or later**. The tools are part of Home
Assistant's own **Home Assistant** AI API, which manages Home Assistant
itself, so they are for **administrators only**, like the panel.

Two kinds of agent can use them:

- **Any MCP client** (Claude, ChatGPT, Claude Code, Cursor...), through
  Home Assistant's [Model Context Protocol Server](https://www.home-assistant.io/integrations/mcp_server/)
  integration. This is the main way.
- **Assist**, Home Assistant's own assistant, when its conversation agent
  is an LLM (Anthropic, OpenAI, Google Generative AI, Ollama...). A voice
  satellite has no user, so it doesn't get them.

## Setup

### MCP clients

1. Add the **Model Context Protocol Server** integration. Its main URL,
   `http://<home-assistant>:8123/api/mcp`, exposes every AI tool to
   administrators by default. Under **Configure**, either keep **Expose
   all AI tools** on or tick **Home Assistant**.
2. Connect your client to that URL as an administrator: see the
   integration's documentation for your client. With Claude Code and a
   long-lived access token from an administrator's profile, for example:

   ```bash
   claude mcp add --transport http home-assistant \
     http://homeassistant.local:8123/api/mcp \
     --header "Authorization: Bearer <token>"
   ```

To let an agent look without changing anything, turn on the MCP Server's
**Read-only** option (Home Assistant 2026.12 and later). The main URL then
only offers the tools that change nothing: `geekmagic__get_catalog`,
`geekmagic__get_views`, `geekmagic__find_entities` and
`geekmagic__render_view`. The URL of the Home Assistant API alone,
`/api/mcp/homeassistant`, ignores that option.

MCP clients also see which tools change things, and which can change or
drop what is already there (`destructive`), so they can ask you before
calling one.

### Assist

1. Set up an LLM conversation agent (Settings > Devices & services > Add
   integration > Anthropic, OpenAI, Google Generative AI, Ollama...).
2. In the agent's options, under **Control Home Assistant**, tick
   **Home Assistant** (keep **Device control** ticked too if you also want
   it to control your devices).
3. Ask it from Assist while logged in as an administrator.

## Tools

| Tool | What it does | Changes |
|------|--------------|---------|
| `geekmagic__get_catalog` | Layouts (each slot's position and size), themes, every widget type with its options and allowed values, and how to write an HTML widget's template | Nothing |
| `geekmagic__get_views` | Every view, and every display with its assigned views and the one on screen | Nothing |
| `geekmagic__find_entities` | Entities to put in widgets, by words in their id, name or area, domain, or the widget type that will show them | Nothing |
| `geekmagic__render_view` | Render a view exactly as a display shows it, with a report of each slot's problems and a link to the image | Nothing |
| `geekmagic__create_view` | A new, empty view with a layout and theme | Adds |
| `geekmagic__duplicate_view` | Copy a view, to rework it without changing what displays show | Adds |
| `geekmagic__update_view` | Rename a view, or change its layout or theme | Changes a view |
| `geekmagic__set_widget` | Put a widget in a slot, replacing what is there | Changes a view |
| `geekmagic__clear_widget` | Empty a slot | Changes a view |
| `geekmagic__assign_views` | Set the views a display cycles through | Changes a display's list |
| `geekmagic__show_view` | Switch a display to one of its views now | Switches the screen |

There is no tool to delete a view: deleting stays in the panel.

A display shows every change to a view assigned to it at once, so agents
are told to rework such a view on a copy (`geekmagic__duplicate_view`) and
assign the copy when it's done, unless you ask for the change in place.

Views and displays can be named by id or by name. Every write is checked
against the widget's options before it is saved, and a refused write says
what was wrong and what is accepted, so the agent can fix it and try again
instead of saving a view that shows nothing.

## Can the agent see the screen?

Not directly: tool results are text. So `geekmagic__render_view` returns
two things:

- **A report for every slot**: its pixel size, its widget, and its
  problems: an entity that doesn't exist, is unavailable, or isn't a
  number where the widget needs one; options the widget can't use; an HTML
  widget's template error, with the reason; a widget that failed to draw;
  an empty slot. Every agent can read this.
- **`image_url`**: a short link to the rendered 240x240 PNG, valid for
  10 minutes. An agent that can fetch URLs (Claude Code can download it
  and look at it) sees exactly what the display will show. The link
  points to the address the agent used to reach Home Assistant, so it
  has to be able to reach that address too. Like the links Home
  Assistant gives camera streams, the link itself is the key (an
  unguessable token, no login), so treat it as you would a camera
  snapshot.

## Entities

`geekmagic__find_entities` lists every entity, like the panel's entity
picker, not only those exposed to Assist: these are administrator tools for
configuring displays, and Home Assistant's own administrator tools aren't
limited to exposed entities either.
