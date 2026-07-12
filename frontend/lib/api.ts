const API_URL =
  typeof window === "undefined"
    ? process.env.INTERNAL_API_URL ||
      process.env.BACKEND_URL ||
      process.env.NEXT_PUBLIC_API_URL ||
      "http://localhost:8000"
    : process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number
  ) {
    super(message);
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string>),
  };
  if (!(options.body instanceof FormData)) {
    headers["Content-Type"] = headers["Content-Type"] || "application/json";
  }

  const res = await fetch(`${API_URL}${path}`, { ...options, headers });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new ApiError(err.detail || "Request failed", res.status);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

export const api = {
  getHealth: () => request<{ status: string; openai_configured: boolean }>("/health"),

  listNotebooks: () => request<Notebook[]>("/api/notebooks"),

  createNotebook: (title: string) =>
    request<Notebook>("/api/notebooks", {
      method: "POST",
      body: JSON.stringify({ title }),
    }),

  updateNotebook: (id: string, data: { title?: string }) =>
    request<Notebook>(`/api/notebooks/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),

  deleteNotebook: (id: string) =>
    request<void>(`/api/notebooks/${id}`, { method: "DELETE" }),

  duplicateNotebook: (id: string) =>
    request<Notebook>(`/api/notebooks/${id}/duplicate`, { method: "POST" }),

  getNotebook: (id: string) => request<Notebook>(`/api/notebooks/${id}`),

  listSources: (notebookId: string) =>
    request<Source[]>(`/api/notebooks/${notebookId}/sources`),

  uploadSource: (notebookId: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<Source>(`/api/notebooks/${notebookId}/sources/upload`, {
      method: "POST",
      body: form,
    });
  },

  addUrlSource: (notebookId: string, url: string) =>
    request<Source>(`/api/notebooks/${notebookId}/sources/url`, {
      method: "POST",
      body: JSON.stringify({ url }),
    }),

  addTextSource: (notebookId: string, title: string, content: string) =>
    request<Source>(`/api/notebooks/${notebookId}/sources/text`, {
      method: "POST",
      body: JSON.stringify({ title, content }),
    }),

  updateSource: (notebookId: string, sourceId: string, data: { enabled?: boolean }) =>
    request<Source>(`/api/notebooks/${notebookId}/sources/${sourceId}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),

  deleteSource: (notebookId: string, sourceId: string) =>
    request<void>(`/api/notebooks/${notebookId}/sources/${sourceId}`, {
      method: "DELETE",
    }),

  getSourceContent: (notebookId: string, sourceId: string) =>
    request<SourceContent>(`/api/notebooks/${notebookId}/sources/${sourceId}/content`),

  getSourceFileUrl: (notebookId: string, sourceId: string) =>
    `${API_URL}/api/notebooks/${notebookId}/sources/${sourceId}/file/download`,

  listConversations: (notebookId: string) =>
    request<Conversation[]>(`/api/notebooks/${notebookId}/conversations`),

  createConversation: (notebookId: string, title = "New chat") =>
    request<Conversation>(`/api/notebooks/${notebookId}/conversations`, {
      method: "POST",
      body: JSON.stringify({ title }),
    }),

  listMessages: (notebookId: string, conversationId: string) =>
    request<Message[]>(
      `/api/notebooks/${notebookId}/conversations/${conversationId}/messages`
    ),

  deleteConversation: (notebookId: string, conversationId: string) =>
    request<void>(`/api/notebooks/${notebookId}/conversations/${conversationId}`, {
      method: "DELETE",
    }),

  deleteMessage: (notebookId: string, conversationId: string, messageId: string) =>
    request<void>(
      `/api/notebooks/${notebookId}/conversations/${conversationId}/messages/${messageId}`,
      { method: "DELETE" }
    ),

  createNote: (notebookId: string, content: string, sourceMessageId?: string) =>
    request<Note>(`/api/notebooks/${notebookId}/notes`, {
      method: "POST",
      body: JSON.stringify({ content, source_message_id: sourceMessageId }),
    }),

  retrySource: (notebookId: string, sourceId: string) =>
    request<Source>(`/api/notebooks/${notebookId}/sources/${sourceId}/retry`, {
      method: "POST",
    }),

  suggestedQuestions: (notebookId: string) =>
    request<{ questions: string[] }>(`/api/notebooks/${notebookId}/suggested-questions`),
};

export interface Notebook {
  id: string;
  title: string;
  description: string | null;
  icon: string | null;
  source_count: number;
  created_at: string;
  updated_at: string;
}

export interface Source {
  id: string;
  notebook_id: string;
  type: string;
  title: string;
  word_count: number;
  token_count: number;
  status: string;
  enabled: boolean;
  metadata_json?: Record<string, unknown>;
  created_at: string;
}

export interface SourceContent {
  id: string;
  title: string;
  type: string;
  parsed_text: string | null;
  metadata_json?: Record<string, unknown>;
}

export interface Conversation {
  id: string;
  notebook_id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface Citation {
  marker: number;
  source_id: string;
  chunk_id: string | null;
  source_title: string;
  page_number: number | null;
  excerpt: string;
  start_offset: number | null;
  end_offset: number | null;
}

export interface Message {
  id: string;
  conversation_id: string;
  role: string;
  content: string;
  citations_json: Citation[] | null;
  source_ids_used: string[] | null;
  created_at: string;
}

export interface Note {
  id: string;
  notebook_id: string;
  content: string;
  source_message_id: string | null;
  created_at: string;
}
