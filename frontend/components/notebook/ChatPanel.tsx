"use client";

import { Citation, Message } from "@/lib/api";
import { renderContentWithCitations } from "@/components/citations/CitationChip";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Copy, Loader2, RefreshCw, Send, StickyNote, ThumbsDown, ThumbsUp, Trash2,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";

interface ChatPanelProps {
  messages: Message[];
  streamingContent: string;
  streamingCitations: Citation[];
  isStreaming: boolean;
  suggestedQuestions: string[];
  openaiConfigured?: boolean;
  onSend: (message: string) => void;
  onCitationClick: (citation: Citation) => void;
  onCopy: (text: string) => void;
  onRegenerate: () => void;
  onAddNote: (message: Message) => void;
  onDeleteMessage: (messageId: string) => void;
}

export function ChatPanel({
  messages,
  streamingContent,
  streamingCitations,
  isStreaming,
  suggestedQuestions,
  openaiConfigured = true,
  onSend,
  onCitationClick,
  onCopy,
  onRegenerate,
  onAddNote,
  onDeleteMessage,
}: ChatPanelProps) {
  const [input, setInput] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamingContent]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isStreaming) return;
    onSend(input.trim());
    setInput("");
  };

  return (
    <div className="flex h-full flex-col bg-nb-bg">
      <div className="flex-1 space-y-4 overflow-y-auto p-4">
        {messages.length === 0 && !streamingContent && (
          <div className="flex h-full flex-col items-center justify-center text-center">
            <h2 className="text-xl font-normal text-nb-text">Upload a source to get started</h2>
            <p className="mt-2 max-w-md text-sm text-nb-muted">
              Add documents on the left, then ask questions. Answers are grounded in your sources with citations.
            </p>
            {suggestedQuestions.length > 0 && (
              <div className="mt-6 flex max-w-lg flex-wrap justify-center gap-2">
                {suggestedQuestions.map((q) => (
                  <button
                    key={q}
                    onClick={() => onSend(q)}
                    className="rounded-full border border-nb-border bg-nb-surface px-4 py-2 text-sm text-nb-text hover:border-nb-accent hover:text-nb-accent"
                  >
                    {q}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}

        {messages.map((msg) => {
          const isError = msg.id === "temp-error" || msg.content.toLowerCase().includes("openai_api_key");
          return (
          <div
            key={msg.id}
            className={`group flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
          >
            <div
              className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                msg.role === "user"
                  ? "bg-[var(--nb-user-bubble)] text-nb-text"
                  : isError
                    ? "border border-red-800/60 bg-red-950/40 text-red-200"
                    : "text-nb-text"
              }`}
            >
              <div className="whitespace-pre-wrap">
                {msg.role === "assistant"
                  ? renderContentWithCitations(msg.content, msg.citations_json, onCitationClick)
                  : msg.content}
              </div>
              {msg.role === "assistant" && (
                <div className="mt-2 flex items-center gap-1 opacity-0 transition group-hover:opacity-100">
                  <button onClick={() => onCopy(msg.content)} className="rounded p-1 hover:bg-nb-hover" title="Copy">
                    <Copy className="h-3.5 w-3.5 text-nb-muted" />
                  </button>
                  <button onClick={onRegenerate} className="rounded p-1 hover:bg-nb-hover" title="Regenerate">
                    <RefreshCw className="h-3.5 w-3.5 text-nb-muted" />
                  </button>
                  <button onClick={() => onAddNote(msg)} className="rounded p-1 hover:bg-nb-hover" title="Save as note">
                    <StickyNote className="h-3.5 w-3.5 text-nb-muted" />
                  </button>
                  <button className="rounded p-1 hover:bg-nb-hover"><ThumbsUp className="h-3.5 w-3.5 text-nb-muted" /></button>
                  <button className="rounded p-1 hover:bg-nb-hover"><ThumbsDown className="h-3.5 w-3.5 text-nb-muted" /></button>
                  <button onClick={() => onDeleteMessage(msg.id)} className="rounded p-1 hover:bg-[#3c1f1f]" title="Delete">
                    <Trash2 className="h-3.5 w-3.5 text-nb-danger" />
                  </button>
                </div>
              )}
            </div>
          </div>
        );
        })}

        {streamingContent && (
          <div className="flex justify-start">
            <div className="max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed text-nb-text">
              <div className="whitespace-pre-wrap">
                {renderContentWithCitations(streamingContent, streamingCitations, onCitationClick)}
              </div>
              {isStreaming && <Loader2 className="mt-2 h-4 w-4 animate-spin text-nb-muted" />}
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <form onSubmit={handleSubmit} className="border-t border-nb-border-subtle bg-nb-bg p-4">
        <div className="mx-auto flex max-w-3xl gap-2">
          <Input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={openaiConfigured ? "Ask a question about your sources..." : "Set OPENAI_API_KEY in .env to enable chat"}
            disabled={isStreaming || !openaiConfigured}
            className="rounded-full border-nb-border bg-nb-surface px-5 py-2.5"
            onKeyDown={(e) => {
              if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) handleSubmit(e);
            }}
          />
          <Button type="submit" disabled={isStreaming || !input.trim() || !openaiConfigured} className="rounded-full px-4">
            {isStreaming ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
          </Button>
        </div>
        <p className="mx-auto mt-1 max-w-3xl text-center text-xs text-nb-muted">Ctrl+Enter to send</p>
      </form>
    </div>
  );
}
