"use client";

import { Source } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  FileText, Globe, FileType, Loader2, Plus, Trash2, Upload, Link as LinkIcon,
} from "lucide-react";
import { useCallback, useRef, useState } from "react";

function SourceIcon({ type }: { type: string }) {
  if (type === "pdf") return <FileText className="h-4 w-4 text-red-400" />;
  if (type === "url") return <Globe className="h-4 w-4 text-nb-accent" />;
  if (type === "docx") return <FileType className="h-4 w-4 text-blue-400" />;
  return <FileText className="h-4 w-4 text-nb-muted" />;
}

interface SourcePanelProps {
  sources: Source[];
  onUpload: (file: File) => Promise<void>;
  onAddUrl: (url: string) => Promise<void>;
  onAddText: (title: string, content: string) => Promise<void>;
  onToggle: (sourceId: string, enabled: boolean) => void;
  onSetAllEnabled: (enabled: boolean) => void;
  onDelete: (sourceId: string) => void;
  onRetry: (sourceId: string) => Promise<void>;
  onSelect: (source: Source) => void;
  selectedSourceId?: string;
}

export function SourcePanel({
  sources,
  onUpload,
  onAddUrl,
  onAddText,
  onToggle,
  onSetAllEnabled,
  onDelete,
  onRetry,
  onSelect,
  selectedSourceId,
}: SourcePanelProps) {
  const fileRef = useRef<HTMLInputElement>(null);
  const [showUrl, setShowUrl] = useState(false);
  const [showText, setShowText] = useState(false);
  const [url, setUrl] = useState("");
  const [textTitle, setTextTitle] = useState("Pasted text");
  const [textContent, setTextContent] = useState("");
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState("");
  const [dragOver, setDragOver] = useState(false);
  const readySources = sources.filter((source) => source.status === "ready");
  const enabledReadyCount = readySources.filter((source) => source.enabled).length;

  const handleFiles = useCallback(async (files: FileList | null) => {
    if (!files?.length) return;
    setUploading(true);
    setUploadError("");
    try {
      for (const file of Array.from(files)) {
        await onUpload(file);
      }
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  }, [onUpload]);

  return (
    <div className="flex h-full flex-col border-r border-nb-border-subtle bg-nb-surface">
      <div className="border-b border-nb-border-subtle p-4">
        <h2 className="text-sm font-medium text-nb-text">Sources</h2>
        <p className="mt-0.5 text-xs text-nb-muted">
          {sources.length} added · {enabledReadyCount}/{readySources.length} selected for chat
        </p>
        {readySources.length > 0 && (
          <div className="mt-2 flex gap-2">
            <button
              type="button"
              className="rounded border border-nb-border px-2 py-1 text-[11px] text-nb-muted hover:bg-nb-hover hover:text-nb-text"
              onClick={() => onSetAllEnabled(true)}
            >
              Select all
            </button>
            <button
              type="button"
              className="rounded border border-nb-border px-2 py-1 text-[11px] text-nb-muted hover:bg-nb-hover hover:text-nb-text"
              onClick={() => onSetAllEnabled(false)}
            >
              Clear all
            </button>
          </div>
        )}
      </div>

      <div className="flex-1 space-y-2 overflow-y-auto p-3">
        {sources.length === 0 ? (
          <div className="rounded-lg border border-dashed border-nb-border p-6 text-center text-sm text-nb-muted">
            Add sources to start chatting with your documents.
          </div>
        ) : (
          sources.map((source) => (
            <div
              key={source.id}
              className={`group flex cursor-pointer items-start gap-2 rounded-lg border p-2 transition ${
                selectedSourceId === source.id
                  ? "border-nb-accent bg-nb-accent-muted"
                  : "border-nb-border-subtle hover:bg-nb-hover"
              }`}
              onClick={() => onSelect(source)}
            >
              <input
                type="checkbox"
                checked={source.enabled}
                onChange={(e) => {
                  e.stopPropagation();
                  onToggle(source.id, e.target.checked);
                }}
                className="mt-1 accent-nb-accent"
                title="Include in chat"
              />
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-1.5">
                  <SourceIcon type={source.type} />
                  <span className="truncate text-sm font-medium text-nb-text">{source.title}</span>
                </div>
                <div className="mt-0.5 flex items-center gap-2 text-xs text-nb-muted">
                  {source.status === "processing" || source.status === "pending" ? (
                    <><Loader2 className="h-3 w-3 animate-spin" /> Processing...</>
                  ) : source.status === "error" ? (
                    <div className="space-y-1">
                      <span className="text-nb-danger">Processing failed</span>
                      {typeof source.metadata_json?.error === "string" && (
                        <p className="line-clamp-2 text-[10px] text-red-300" title={source.metadata_json.error}>
                          {source.metadata_json.error}
                        </p>
                      )}
                      <button
                        type="button"
                        onClick={(e) => { e.stopPropagation(); onRetry(source.id); }}
                        className="text-[10px] text-nb-accent hover:underline"
                      >
                        Retry processing
                      </button>
                    </div>
                  ) : (
                    <span>
                      {source.word_count.toLocaleString()} words
                      {source.metadata_json?.embeddings_available === false && (
                        <span className="text-amber-400"> · no embeddings</span>
                      )}
                    </span>
                  )}
                </div>
              </div>
              <button
                onClick={(e) => { e.stopPropagation(); onDelete(source.id); }}
                className="rounded p-1 opacity-0 hover:bg-[#3c1f1f] group-hover:opacity-100"
              >
                <Trash2 className="h-3.5 w-3.5 text-nb-danger" />
              </button>
            </div>
          ))
        )}
      </div>

      <div className="space-y-2 border-t border-nb-border-subtle p-3">
        {uploadError && (
          <p className="rounded-lg bg-[#3c1f1f] px-3 py-2 text-xs text-nb-danger">{uploadError}</p>
        )}
        <div
          className={`rounded-lg border-2 border-dashed p-4 text-center transition ${
            dragOver ? "border-nb-accent bg-nb-accent-muted" : "border-nb-border"
          }`}
          onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(e) => { e.preventDefault(); setDragOver(false); handleFiles(e.dataTransfer.files); }}
        >
          <input
            ref={fileRef}
            type="file"
            multiple
            accept=".pdf,.txt,.md,.docx"
            className="hidden"
            onChange={(e) => handleFiles(e.target.files)}
          />
          <Button
            variant="secondary"
            className="w-full"
            disabled={uploading}
            onClick={() => fileRef.current?.click()}
          >
            {uploading ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Upload className="mr-2 h-4 w-4" />}
            Upload files (multiple)
          </Button>
        </div>

        <div className="flex gap-2">
          <Button
            variant="ghost"
            className="flex-1 text-xs"
            onClick={() => { setShowUrl(!showUrl); setShowText(false); }}
          >
            <LinkIcon className="mr-1 h-3.5 w-3.5" /> URL
          </Button>
          <Button
            variant="ghost"
            className="flex-1 text-xs"
            onClick={() => { setShowText(!showText); setShowUrl(false); }}
          >
            <Plus className="mr-1 h-3.5 w-3.5" /> Paste text
          </Button>
        </div>

        {showUrl && (
          <div className="space-y-2">
            <Input placeholder="https://..." value={url} onChange={(e) => setUrl(e.target.value)} />
            <Button
              className="w-full"
              onClick={async () => {
                if (url) { await onAddUrl(url); setUrl(""); setShowUrl(false); }
              }}
            >
              Add URL
            </Button>
          </div>
        )}

        {showText && (
          <div className="space-y-2">
            <Input value={textTitle} onChange={(e) => setTextTitle(e.target.value)} placeholder="Title" />
            <textarea
              value={textContent}
              onChange={(e) => setTextContent(e.target.value)}
              placeholder="Paste your text here..."
              className="h-24 w-full rounded-lg border border-nb-border bg-nb-bg p-2 text-sm text-nb-text placeholder:text-nb-muted focus:border-nb-accent focus:outline-none focus:ring-2 focus:ring-nb-accent/20"
            />
            <Button
              className="w-full"
              onClick={async () => {
                if (textContent) {
                  await onAddText(textTitle, textContent);
                  setTextContent("");
                  setShowText(false);
                }
              }}
            >
              Add text
            </Button>
          </div>
        )}
      </div>
    </div>
  );
}
