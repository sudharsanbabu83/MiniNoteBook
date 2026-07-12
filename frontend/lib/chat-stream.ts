const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface ChatStreamCallbacks {
  onToken: (token: string) => void;
  onCitations: (citations: unknown[], sourceIds: string[]) => void;
  onMeta: (conversationId: string) => void;
  onError: (error: string) => void;
  onDone: () => void;
}

export async function streamChat(
  notebookId: string,
  message: string,
  callbacks: ChatStreamCallbacks,
  options?: {
    conversationId?: string;
    enabledSourceIds?: string[];
  }
): Promise<void> {
  const res = await fetch(`${API_URL}/api/notebooks/${notebookId}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      message,
      conversation_id: options?.conversationId,
      enabled_source_ids: options?.enabledSourceIds,
    }),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Chat failed" }));
    callbacks.onError(err.detail || "Chat failed");
    return;
  }

  const reader = res.body?.getReader();
  if (!reader) {
    callbacks.onError("No response stream");
    return;
  }

  const decoder = new TextDecoder();
  let buffer = "";
  let hadError = false;
  let sawDone = false;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split("\n\n");
    buffer = parts.pop() || "";

    for (const part of parts) {
      const lines = part.split("\n");
      let eventType = "message";
      let data = "";

      for (const line of lines) {
        if (line.startsWith("event:")) eventType = line.slice(6).trim();
        if (line.startsWith("data:")) data = line.slice(5).trim();
      }

      if (!data) continue;

      try {
        const parsed = JSON.parse(data);
        if (eventType === "token") callbacks.onToken(parsed.content);
        else if (eventType === "citation_map") {
          callbacks.onCitations(parsed.citations || [], parsed.source_ids_used || []);
        } else if (eventType === "meta") {
          callbacks.onMeta(parsed.conversation_id);
        } else if (eventType === "error") {
          hadError = true;
          callbacks.onError(parsed.content);
        } else if (eventType === "done") {
          sawDone = true;
          callbacks.onDone();
        }
      } catch {
        // ignore parse errors
      }
    }
  }
  if (!hadError && !sawDone) {
    callbacks.onDone();
  }
}
