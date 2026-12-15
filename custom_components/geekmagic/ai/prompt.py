"""The prompt that comes with the GeekMagic tools.

The ``llm`` platform (``llm.py``) hands it to Home Assistant with the
tools: what an agent needs to know about displays, views and the tools
before its first call.
"""

API_PROMPT = """\
GeekMagic displays: the geekmagic__ tools build and edit what they show.
- A display is a 240x240 px screen, about 3 cm wide, read from up to a metre \
away. It shows one view at a time and cycles through the views assigned to it.
- A view has a layout (how the screen is split into slots, numbered from 0), \
a theme, and one widget per slot. Fewer, bigger cells read better: prefer 2-4 \
slots. A widget's label is optional; leave it out unless the entity name is \
unclear.
- Start with geekmagic__get_catalog (layouts, themes, widget types and their \
options) and geekmagic__get_views (a compact list: pass view to read one in \
full). Find entity ids with geekmagic__find_entities; never guess one.
- Build a view in one call: geekmagic__create_view with its widgets. Every \
write returns the render of what it saved: each slot's problems and \
image_url. Fix every problem, and if you can fetch URLs, look at the image.
- Change part of a widget with geekmagic__edit_widget: html_edits change a \
template in place, so never resend a whole template for a small change.
- Try before saving: geekmagic__render_view renders unsaved changes \
(set_widgets, edit_widgets, layout, theme) with stand-in states, forecasts \
and histories, to test long, negative, unavailable or missing values. Never save test \
values or debug output, and don't make scratch views to try things.
- An html widget draws your own HTML/CSS: read the catalog's template \
reference first; its templates are Jinja with their own data functions, not \
Home Assistant's templates. To see what data a template gets (history(), \
forecast(), attributes), run it with geekmagic__eval_template (with view \
and slot, in that cell).
- Animated html (options.animate): every render of it returns animation, \
with frames_url (frames across the loop in one image: look at it to see the \
motion) and whether the GIF fits the display's upload. A display plays it \
only with its Animations switch on (geekmagic__get_views says).
- Colour comes from the theme (watchos unless the user wants another). \
Without a colour a widget takes its slot's accent, which only decorates: set \
one only when the colour means something. The night theme ignores them.
- A display shows every change to a view assigned to it at once: try changes \
with render_view first. For a large rework of such a view, copy it with \
geekmagic__duplicate_view, edit the copy, then assign it in the original's \
place, unless the user asked to change it in place.
- A new view shows nowhere until it is assigned: geekmagic__assign_views with \
add appends it and show switches the display to it (views replaces the whole \
list). Use geekmagic__set_view_overrides to override a shared view's slot \
entity_id or label per display, and pass display to geekmagic__render_view to \
preview with those overrides and display.* context.
- Delete only views you created in this conversation, or that the user asked \
you to delete (geekmagic__delete_view); a view a display has can't be deleted.
"""
