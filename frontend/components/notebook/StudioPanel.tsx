"use client";

import {
  AudioLines, FileText, HelpCircle, Layers, Layout, Lock,
  Presentation, Table, Clock, BookOpen, Brain,
} from "lucide-react";

const ARTIFACTS = [
  { id: "audio", label: "Audio Overview", icon: AudioLines },
  { id: "study", label: "Study Guide", icon: BookOpen },
  { id: "faq", label: "FAQ", icon: HelpCircle },
  { id: "timeline", label: "Timeline", icon: Clock },
  { id: "briefing", label: "Briefing Doc", icon: FileText },
  { id: "flashcards", label: "Flashcards", icon: Layers },
  { id: "quiz", label: "Quiz", icon: Brain },
  { id: "slides", label: "Slide Deck", icon: Presentation },
  { id: "table", label: "Data Table", icon: Table },
  { id: "infographic", label: "Infographic", icon: Layout },
];

export function StudioPanel() {
  return (
    <div className="flex h-full flex-col border-l border-nb-border-subtle bg-nb-surface">
      <div className="border-b border-nb-border-subtle p-4">
        <h2 className="text-sm font-medium text-nb-text">Studio</h2>
        <p className="mt-0.5 text-xs text-nb-muted">Generate artifacts from sources</p>
      </div>
      <div className="flex-1 overflow-y-auto p-3">
        <div className="grid grid-cols-2 gap-2">
          {ARTIFACTS.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              disabled
              title="Coming in Phase 2"
              className="flex cursor-not-allowed flex-col items-center gap-2 rounded-xl border border-nb-border-subtle bg-nb-elevated p-3 text-center opacity-70"
            >
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-nb-bg">
                <Icon className="h-4 w-4 text-nb-muted" />
              </div>
              <span className="text-xs font-medium text-nb-text">{label}</span>
              <Lock className="h-3 w-3 text-nb-muted" />
            </button>
          ))}
        </div>
        <p className="mt-4 text-center text-xs text-nb-muted">
          Studio artifacts coming in Phase 2
        </p>
      </div>
    </div>
  );
}
