"use client";

import { Notebook } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { BookOpen, MoreVertical, Copy, Trash2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

interface NotebookCardProps {
  notebook: Notebook;
  onRename: (id: string, title: string) => void;
  onDuplicate: (id: string) => void;
  onDelete: (id: string) => void;
}

export function NotebookCard({ notebook, onRename, onDuplicate, onDelete }: NotebookCardProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState(notebook.title);

  const saveTitle = () => {
    if (title.trim() && title !== notebook.title) {
      onRename(notebook.id, title.trim());
    }
    setEditing(false);
  };

  return (
    <Card className="group relative p-4">
      <Link href={`/notebook/${notebook.id}`} className="block">
        <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-lg bg-nb-accent-muted">
          <BookOpen className="h-5 w-5 text-nb-accent" />
        </div>
        {editing ? (
          <input
            autoFocus
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            onBlur={saveTitle}
            onKeyDown={(e) => e.key === "Enter" && saveTitle()}
            className="w-full rounded border border-nb-border bg-nb-bg px-2 py-1 text-sm text-nb-text"
            onClick={(e) => e.preventDefault()}
          />
        ) : (
          <h3 className="line-clamp-2 font-medium text-nb-text">{notebook.title}</h3>
        )}
        <p className="mt-1 text-xs text-nb-muted">
          {notebook.source_count} source{notebook.source_count !== 1 ? "s" : ""} ·{" "}
          {new Date(notebook.updated_at).toLocaleDateString()}
        </p>
      </Link>
      <div className="absolute right-2 top-2">
        <button
          onClick={() => setMenuOpen(!menuOpen)}
          className="rounded p-1 opacity-0 transition group-hover:opacity-100 hover:bg-nb-hover"
        >
          <MoreVertical className="h-4 w-4 text-nb-muted" />
        </button>
        {menuOpen && (
          <div className="absolute right-0 z-10 mt-1 w-36 rounded-lg border border-nb-border bg-nb-elevated py-1 shadow-lg">
            <button
              className="flex w-full items-center gap-2 px-3 py-2 text-sm text-nb-text hover:bg-nb-hover"
              onClick={() => { setEditing(true); setMenuOpen(false); }}
            >
              Rename
            </button>
            <button
              className="flex w-full items-center gap-2 px-3 py-2 text-sm text-nb-text hover:bg-nb-hover"
              onClick={() => { onDuplicate(notebook.id); setMenuOpen(false); }}
            >
              <Copy className="h-3.5 w-3.5" /> Duplicate
            </button>
            <button
              className="flex w-full items-center gap-2 px-3 py-2 text-sm text-nb-danger hover:bg-[#3c1f1f]"
              onClick={() => { onDelete(notebook.id); setMenuOpen(false); }}
            >
              <Trash2 className="h-3.5 w-3.5" /> Delete
            </button>
          </div>
        )}
      </div>
    </Card>
  );
}
