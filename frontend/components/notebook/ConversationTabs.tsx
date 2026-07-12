"use client";

import { Conversation } from "@/lib/api";
import { Plus, X } from "lucide-react";

interface ConversationTabsProps {
  conversations: Conversation[];
  activeId: string | null;
  onSelect: (id: string) => void;
  onNew: () => void;
  onDelete: (id: string) => void;
}

export function ConversationTabs({
  conversations,
  activeId,
  onSelect,
  onNew,
  onDelete,
}: ConversationTabsProps) {
  return (
    <div className="flex items-center gap-1 overflow-x-auto border-b border-nb-border-subtle bg-nb-surface px-2 py-1">
      <button
        onClick={onNew}
        className="flex shrink-0 items-center gap-1 rounded-lg px-2 py-1.5 text-xs text-nb-accent hover:bg-nb-hover"
      >
        <Plus className="h-3.5 w-3.5" /> New chat
      </button>
      {conversations.map((conv) => (
        <div
          key={conv.id}
          className={`group flex shrink-0 cursor-pointer items-center gap-1 rounded-lg px-3 py-1.5 text-xs ${
            activeId === conv.id ? "bg-nb-accent-muted text-nb-accent" : "text-nb-muted hover:bg-nb-hover hover:text-nb-text"
          }`}
          onClick={() => onSelect(conv.id)}
        >
          <span className="max-w-[120px] truncate">{conv.title}</span>
          <button
            onClick={(e) => { e.stopPropagation(); onDelete(conv.id); }}
            className="rounded p-0.5 opacity-0 hover:bg-nb-hover group-hover:opacity-100"
          >
            <X className="h-3 w-3" />
          </button>
        </div>
      ))}
    </div>
  );
}
