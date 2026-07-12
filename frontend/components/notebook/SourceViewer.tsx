"use client";

import { Citation, Source, SourceContent } from "@/lib/api";
import { ChevronLeft, ChevronRight, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";

interface SourceViewerProps {
  source: Source | null;
  content: SourceContent | null;
  fileUrl: string | null;
  highlight?: Citation | null;
  onClose: () => void;
}

type PageRange = { start: number; end: number };

function getPageRange(
  pageNumber: number,
  metadata?: Record<string, unknown>
): PageRange | null {
  const pageTexts = metadata?.page_texts as { page: number; length: number }[] | undefined;
  if (!pageTexts?.length) return null;

  let offset = 0;
  for (const entry of [...pageTexts].sort((a, b) => a.page - b.page)) {
    if (entry.page === pageNumber) {
      return { start: offset, end: offset + entry.length };
    }
    offset += entry.length + 2;
  }
  return null;
}

function findExcerptRange(
  text: string,
  excerpt: string,
  pageRange?: PageRange | null
): { start: number; end: number } | null {
  const searchIn = pageRange ? text.slice(pageRange.start, pageRange.end) : text;
  const baseOffset = pageRange?.start ?? 0;

  const candidates = [excerpt.slice(0, 300), excerpt.slice(0, 160), excerpt.slice(0, 80)].filter(Boolean);
  for (const candidate of candidates) {
    const idx = searchIn.toLowerCase().indexOf(candidate.toLowerCase());
    if (idx !== -1) {
      return { start: baseOffset + idx, end: baseOffset + idx + candidate.length };
    }
  }

  const words = excerpt.split(/\s+/).filter((w) => w.length > 3).slice(0, 8);
  if (words.length >= 3) {
    const pattern = words.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("[\\s\\n]+");
    const match = searchIn.match(new RegExp(pattern, "i"));
    if (match?.index !== undefined) {
      return { start: baseOffset + match.index, end: baseOffset + match.index + match[0].length };
    }
  }

  return null;
}

export function SourceViewer({ source, content, fileUrl, highlight, onClose }: SourceViewerProps) {
  const [page, setPage] = useState(1);
  const highlightRef = useRef<HTMLDivElement>(null);

  const totalPages =
    (source?.metadata_json?.pages as number | undefined) ||
    (content?.metadata_json?.pages as number | undefined) ||
    1;

  useEffect(() => {
    if (highlight?.page_number) setPage(highlight.page_number);
  }, [highlight]);

  useEffect(() => {
    highlightRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [highlight, content]);

  const highlightSnippet = useMemo(() => {
    if (!highlight?.excerpt) return null;
    return highlight.excerpt.slice(0, 300);
  }, [highlight]);

  const textView = useMemo(() => {
    const text = content?.parsed_text || "";
    if (!text) return { before: "", match: "", after: "", loading: true };

    if (!highlightSnippet) {
      return { before: text, match: "", after: "", loading: false };
    }

    const pageRange = highlight?.page_number
      ? getPageRange(highlight.page_number, content?.metadata_json)
      : null;
    const matchRange = findExcerptRange(text, highlight.excerpt, pageRange)
      ?? findExcerptRange(text, highlight.excerpt);

    if (!matchRange) {
      return { before: text, match: "", after: "", loading: false };
    }

    const contextStart = Math.max(0, matchRange.start - 400);
    const contextEnd = Math.min(text.length, matchRange.end + 400);
    return {
      before: text.slice(contextStart, matchRange.start),
      match: text.slice(matchRange.start, matchRange.end),
      after: text.slice(matchRange.end, contextEnd),
      loading: false,
    };
  }, [content, highlight, highlightSnippet]);

  if (!source) return null;

  const pdfUrl = fileUrl && source.type === "pdf" ? `${fileUrl}#page=${page}` : null;

  return (
    <div className="absolute inset-0 z-20 flex flex-col bg-nb-bg">
      <div className="flex items-center justify-between border-b border-nb-border-subtle bg-nb-surface px-4 py-3">
        <div>
          <h3 className="font-medium text-nb-text">{source.title}</h3>
          <p className="text-xs capitalize text-nb-muted">
            {source.type}
            {highlight?.page_number ? ` · Page ${highlight.page_number}` : ""}
          </p>
        </div>
        <button onClick={onClose} className="rounded p-2 hover:bg-nb-hover">
          <X className="h-5 w-5 text-nb-muted" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-4">
        {highlightSnippet && (
          <div ref={highlightRef} className="mb-4 rounded-lg border border-[#5a4c1b] bg-nb-highlight p-3 text-sm">
            <strong className="text-yellow-300">Cited passage</strong>
            <p className="mt-1 text-nb-text">{highlightSnippet}</p>
          </div>
        )}

        {source.type === "pdf" && pdfUrl && (
          <div className="mb-4 flex flex-col items-center gap-3">
            <iframe
              key={page}
              src={pdfUrl}
              title={source.title}
              className="h-[420px] w-full max-w-3xl rounded-lg border border-nb-border bg-nb-elevated"
            />
            {totalPages > 1 && (
              <div className="flex items-center gap-2 text-sm text-nb-text">
                <button
                  disabled={page <= 1}
                  onClick={() => setPage(page - 1)}
                  className="rounded p-1 hover:bg-nb-hover disabled:opacity-50"
                >
                  <ChevronLeft className="h-4 w-4" />
                </button>
                <span>
                  Page {page} of {totalPages}
                </span>
                <button
                  disabled={page >= totalPages}
                  onClick={() => setPage(page + 1)}
                  className="rounded p-1 hover:bg-nb-hover disabled:opacity-50"
                >
                  <ChevronRight className="h-4 w-4" />
                </button>
              </div>
            )}
          </div>
        )}

        <div className="prose prose-sm max-w-none">
          <pre className="whitespace-pre-wrap font-sans text-sm text-nb-text">
            {textView.loading ? (
              "Loading..."
            ) : (
              <>
                {textView.before}
                {textView.match ? (
                  <mark className="rounded bg-yellow-500/30 px-0.5 text-nb-text">{textView.match}</mark>
                ) : null}
                {textView.after}
              </>
            )}
          </pre>
        </div>
      </div>
    </div>
  );
}
