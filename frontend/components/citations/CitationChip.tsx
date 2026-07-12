"use client";

import type { Citation } from "@/lib/api";

interface CitationChipProps {
  marker: number;
  citation?: Citation;
  onClick?: (citation: Citation) => void;
}

export function CitationChip({ marker, citation, onClick }: CitationChipProps) {
  const clickable = Boolean(citation && onClick);
  return (
    <button
      type="button"
      onClick={() => citation && onClick?.(citation)}
      disabled={!clickable}
      className={`mx-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded px-1 text-xs font-medium ${
        clickable
          ? "cursor-pointer bg-nb-accent-muted text-nb-accent hover:bg-[#243a5c] hover:text-nb-accent-hover"
          : "cursor-default bg-nb-elevated text-nb-muted"
      }`}
      title={citation?.excerpt || `Citation ${marker}`}
    >
      {marker}
    </button>
  );
}

export function renderContentWithCitations(
  content: string,
  citations: Citation[] | null | undefined,
  onCitationClick?: (citation: Citation) => void
) {
  const citationMap = new Map(citations?.map((c) => [Number(c.marker), c]) || []);
  const parts = content.split(/(\[\d+\])/g);

  return parts.map((part, i) => {
    const match = part.match(/^\[(\d+)\]$/);
    if (match) {
      const marker = parseInt(match[1], 10);
      return (
        <CitationChip
          key={i}
          marker={marker}
          citation={citationMap.get(marker)}
          onClick={onCitationClick}
        />
      );
    }
    return <span key={i}>{part}</span>;
  });
}
