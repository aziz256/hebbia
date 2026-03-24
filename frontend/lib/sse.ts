import type { SSEEvent } from "./types";

const BACKEND =
  process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000";

export function subscribeToCell(
  cellId: string,
  onEvent: (event: SSEEvent) => void,
  onDone: () => void,
  onError: (err: string) => void
): () => void {
  const url = `${BACKEND}/api/cells/${cellId}/stream`;
  const eventSource = new EventSource(url);

  eventSource.onmessage = (e) => {
    try {
      const event: SSEEvent = JSON.parse(e.data);
      onEvent(event);
      if (event.type === "DONE") {
        onDone();
        eventSource.close();
      } else if (event.type === "ERROR") {
        onError(event.text);
        eventSource.close();
      }
    } catch {
      // ignore parse errors
    }
  };

  eventSource.onerror = () => {
    onError("Connection lost");
    eventSource.close();
  };

  return () => eventSource.close();
}
