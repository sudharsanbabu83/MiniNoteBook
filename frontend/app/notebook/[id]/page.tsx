"use client";

import { ChatPanel } from "@/components/notebook/ChatPanel";
import { ConversationTabs } from "@/components/notebook/ConversationTabs";
import { SourcePanel } from "@/components/notebook/SourcePanel";
import { SourceViewer } from "@/components/notebook/SourceViewer";
import { StudioPanel } from "@/components/notebook/StudioPanel";
import { api, ApiError, Citation, Message, Source, SourceContent } from "@/lib/api";
import { streamChat } from "@/lib/chat-stream";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Loader2 } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

export default function NotebookPage() {
  const { id } = useParams<{ id: string }>();

  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [streamingContent, setStreamingContent] = useState("");
  const [streamingCitations, setStreamingCitations] = useState<Citation[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [selectedSource, setSelectedSource] = useState<Source | null>(null);
  const [sourceContent, setSourceContent] = useState<SourceContent | null>(null);
  const [fileUrl, setFileUrl] = useState<string | null>(null);
  const [highlight, setHighlight] = useState<Citation | null>(null);
  const [showSourceViewer, setShowSourceViewer] = useState(false);
  const [citationError, setCitationError] = useState<string | null>(null);
  const [leftOpen, setLeftOpen] = useState(true);
  const [rightOpen, setRightOpen] = useState(true);
  const openSourceRequestRef = useRef(0);

  const { data: notebook, isLoading: nbLoading } = useQuery({
    queryKey: ["notebook", id],
    queryFn: () => api.getNotebook(id),
    enabled: !!id,
  });

  const { data: sources = [], refetch: refetchSources } = useQuery({
    queryKey: ["sources", id],
    queryFn: () => api.listSources(id),
    enabled: !!id,
    refetchInterval: (query) => {
      const data = query.state.data as Source[] | undefined;
      return data?.some((s) => s.status === "pending" || s.status === "processing") ? 3000 : false;
    },
  });

  const { data: conversations = [], refetch: refetchConversations } = useQuery({
    queryKey: ["conversations", id],
    queryFn: () => api.listConversations(id),
    enabled: !!id,
  });

  const { data: health } = useQuery({
    queryKey: ["health"],
    queryFn: () => api.getHealth(),
    staleTime: 60_000,
  });

  const openaiConfigured = health?.openai_configured ?? true;

  const { data: suggestedQuestions = [] } = useQuery({
    queryKey: ["suggested", id],
    queryFn: async () => {
      const res = await api.suggestedQuestions(id);
      return res.questions;
    },
    enabled: !!id && sources.some((s) => s.status === "ready"),
  });

  useEffect(() => {
    if (conversations.length > 0 && !activeConversationId) {
      setActiveConversationId(conversations[0].id);
    }
  }, [conversations, activeConversationId]);

  const loadMessages = useCallback(async (convId: string) => {
    const msgs = await api.listMessages(id, convId);
    setMessages(msgs);
  }, [id]);

  useEffect(() => {
    if (activeConversationId) loadMessages(activeConversationId);
  }, [activeConversationId, loadMessages]);

  const enabledSourceIds = sources.filter((s) => s.enabled && s.status === "ready").map((s) => s.id);

  const handleSend = async (message: string) => {
    if (isStreaming) return;
    if (enabledSourceIds.length === 0) {
      setMessages((prev) => [
        ...prev,
        {
          id: `temp-user-${Date.now()}`,
          conversation_id: activeConversationId || "",
          role: "user",
          content: message,
          citations_json: null,
          source_ids_used: null,
          created_at: new Date().toISOString(),
        },
        {
          id: `temp-error-${Date.now()}`,
          conversation_id: activeConversationId || "",
          role: "assistant",
          content: "No sources selected. Check at least one ready source on the left, then try again.",
          citations_json: null,
          source_ids_used: null,
          created_at: new Date().toISOString(),
        },
      ]);
      return;
    }

    setIsStreaming(true);
    setStreamingContent("");
    setStreamingCitations([]);

    const tempUserMsg: Message = {
      id: "temp-user",
      conversation_id: activeConversationId || "",
      role: "user",
      content: message,
      citations_json: null,
      source_ids_used: null,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, tempUserMsg]);

    let convId = activeConversationId;
    let streamErrored = false;
    let errorContent = "";

    await streamChat(id, message, {
      onToken: (t) => setStreamingContent((prev) => prev + t),
      onCitations: (citations) => setStreamingCitations(citations as Citation[]),
      onMeta: (conversationId) => {
        convId = conversationId;
        if (!activeConversationId) setActiveConversationId(conversationId);
      },
      onError: (err) => {
        streamErrored = true;
        errorContent = err;
        setStreamingContent("");
        setIsStreaming(false);
      },
      onDone: async () => {
        if (convId) {
          const msgs = await api.listMessages(id, convId);
          if (streamErrored && errorContent) {
            setMessages([
              ...msgs,
              {
                id: "temp-error",
                conversation_id: convId,
                role: "assistant",
                content: errorContent,
                citations_json: null,
                source_ids_used: null,
                created_at: new Date().toISOString(),
              },
            ]);
          } else {
            setMessages(msgs);
          }
          refetchConversations();
        }
        setIsStreaming(false);
        if (!streamErrored) {
          setStreamingContent("");
          setStreamingCitations([]);
        }
      },
    }, {
      conversationId: activeConversationId || undefined,
      enabledSourceIds: enabledSourceIds.length > 0 ? enabledSourceIds : undefined,
    });
  };

  const openSource = async (source: Source, citation?: Citation) => {
    const requestId = ++openSourceRequestRef.current;
    setSelectedSource(source);
    setHighlight(citation || null);
    setShowSourceViewer(true);
    setSourceContent(null);
    if (source.type === "pdf") {
      setFileUrl(api.getSourceFileUrl(id, source.id));
    } else {
      setFileUrl(null);
    }
    try {
      const content = await api.getSourceContent(id, source.id);
      if (requestId !== openSourceRequestRef.current) return;
      setSourceContent(content);
    } catch {
      if (requestId !== openSourceRequestRef.current) return;
      setCitationError("Could not load source content.");
    }
  };

  const handleCitationClick = async (citation: Citation) => {
    setCitationError(null);
    let source = sources.find((s) => s.id === citation.source_id);
    if (!source) {
      try {
        const latestSources = await api.listSources(id);
        source = latestSources.find((s) => s.id === citation.source_id);
      } catch {
        setCitationError("Could not load the cited source.");
        return;
      }
    }
    if (!source) {
      setCitationError(
        citation.source_title
          ? `Source "${citation.source_title}" is no longer available.`
          : "The cited source is no longer available."
      );
      return;
    }
    await openSource(source, citation);
  };

  if (nbLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-nb-bg">
        <Loader2 className="h-8 w-8 animate-spin text-nb-accent" />
      </div>
    );
  }

  return (
    <div className="flex h-screen flex-col bg-nb-bg">
      <header className="flex items-center gap-3 border-b border-nb-border-subtle bg-nb-surface px-4 py-2">
        <Link href="/dashboard" className="rounded p-2 hover:bg-nb-hover">
          <ArrowLeft className="h-4 w-4 text-nb-muted" />
        </Link>
        <h1 className="font-medium text-nb-text">{notebook?.title || "Notebook"}</h1>
        <div className="ml-auto flex gap-2 lg:hidden">
          <button
            onClick={() => setLeftOpen(!leftOpen)}
            className="rounded border border-nb-border bg-nb-elevated px-2 py-1 text-xs text-nb-text hover:bg-nb-hover"
          >
            Sources
          </button>
          <button
            onClick={() => setRightOpen(!rightOpen)}
            className="rounded border border-nb-border bg-nb-elevated px-2 py-1 text-xs text-nb-text hover:bg-nb-hover"
          >
            Studio
          </button>
        </div>
      </header>

      {!openaiConfigured && (
        <div className="border-b border-amber-900/50 bg-amber-950/40 px-4 py-2 text-center text-sm text-amber-200">
          Chat is disabled: set a valid <code className="rounded bg-black/30 px-1">OPENAI_API_KEY</code> in{" "}
          <code className="rounded bg-black/30 px-1">.env</code>, then run{" "}
          <code className="rounded bg-black/30 px-1">docker compose up -d --force-recreate backend worker</code>
        </div>
      )}

      <ConversationTabs
        conversations={conversations}
        activeId={activeConversationId}
        onSelect={(convId) => setActiveConversationId(convId)}
        onNew={async () => {
          const conv = await api.createConversation(id);
          setActiveConversationId(conv.id);
          setMessages([]);
          refetchConversations();
        }}
        onDelete={async (convId) => {
          await api.deleteConversation(id, convId);
          if (activeConversationId === convId) {
            setActiveConversationId(null);
            setMessages([]);
          }
          refetchConversations();
        }}
      />

      <div className="flex flex-1 overflow-hidden">
        <div className={`${leftOpen ? "block" : "hidden"} w-full lg:block lg:w-72 shrink-0`}>
          <SourcePanel
            sources={sources}
            onUpload={async (file) => {
              try {
                await api.uploadSource(id, file);
                refetchSources();
              } catch (err) {
                throw err instanceof ApiError ? err : new Error("Upload failed");
              }
            }}
            onAddUrl={async (url) => {
              await api.addUrlSource(id, url);
              refetchSources();
            }}
            onAddText={async (title, content) => {
              await api.addTextSource(id, title, content);
              refetchSources();
            }}
            onToggle={async (sourceId, enabled) => {
              await api.updateSource(id, sourceId, { enabled });
              refetchSources();
            }}
            onSetAllEnabled={async (enabled) => {
              const targetSources = sources.filter((s) => s.status === "ready" && s.enabled !== enabled);
              await Promise.all(targetSources.map((s) => api.updateSource(id, s.id, { enabled })));
              refetchSources();
            }}
            onDelete={async (sourceId) => {
              await api.deleteSource(id, sourceId);
              refetchSources();
            }}
            onRetry={async (sourceId) => {
              await api.retrySource(id, sourceId);
              refetchSources();
            }}
            onSelect={(source) => openSource(source)}
            selectedSourceId={selectedSource?.id}
          />
        </div>

        <div className="relative flex-1 min-w-0">
          {citationError && (
            <div className="absolute left-4 right-4 top-3 z-10 flex items-center justify-between rounded-lg border border-red-800/60 bg-red-950/90 px-3 py-2 text-sm text-red-200">
              <span>{citationError}</span>
              <button
                onClick={() => setCitationError(null)}
                className="ml-3 rounded px-2 py-0.5 text-xs hover:bg-red-900/60"
              >
                Dismiss
              </button>
            </div>
          )}
          <ChatPanel
            messages={messages.filter((m) => m.id !== "temp-user" || isStreaming)}
            streamingContent={streamingContent}
            streamingCitations={streamingCitations}
            isStreaming={isStreaming}
            suggestedQuestions={suggestedQuestions}
            openaiConfigured={openaiConfigured}
            onSend={handleSend}
            onCitationClick={handleCitationClick}
            onCopy={(text) => navigator.clipboard.writeText(text)}
            onRegenerate={() => {
              const lastUser = [...messages].reverse().find((m) => m.role === "user");
              if (lastUser) handleSend(lastUser.content);
            }}
            onAddNote={async (msg) => {
              await api.createNote(id, msg.content, msg.id);
            }}
            onDeleteMessage={async (messageId) => {
              if (!activeConversationId) return;
              await api.deleteMessage(id, activeConversationId, messageId);
              loadMessages(activeConversationId);
            }}
          />
          {showSourceViewer && (
            <SourceViewer
              source={selectedSource}
              content={sourceContent}
              fileUrl={fileUrl}
              highlight={highlight}
              onClose={() => setShowSourceViewer(false)}
            />
          )}
        </div>

        <div className={`${rightOpen ? "block" : "hidden"} w-full lg:block lg:w-72 shrink-0`}>
          <StudioPanel />
        </div>
      </div>
    </div>
  );
}
