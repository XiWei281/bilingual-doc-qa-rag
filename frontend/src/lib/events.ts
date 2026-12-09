// ponytail: one window event keeps the sidebar list fresh; a store is overkill for one list.
const CONVERSATIONS_CHANGED = "conversations-changed";

export function notifyConversationsChanged() {
  window.dispatchEvent(new Event(CONVERSATIONS_CHANGED));
}

export function onConversationsChanged(handler: () => void): () => void {
  window.addEventListener(CONVERSATIONS_CHANGED, handler);
  return () => window.removeEventListener(CONVERSATIONS_CHANGED, handler);
}
