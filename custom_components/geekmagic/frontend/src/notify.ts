/**
 * A toast. Home Assistant's shell listens for ``hass-notification`` on the
 * document, so any element in the panel can raise one by bubbling it.
 */
export function notify(host: EventTarget, message: string): void {
  host.dispatchEvent(
    new CustomEvent("hass-notification", { detail: { message }, bubbles: true, composed: true })
  );
}