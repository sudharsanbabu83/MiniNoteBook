"use client";

import { NotebookCard } from "@/components/notebook/NotebookCard";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { Loader2, Plus } from "lucide-react";

export default function DashboardPage() {
  const router = useRouter();
  const queryClient = useQueryClient();

  const { data: notebooks = [], isLoading } = useQuery({
    queryKey: ["notebooks"],
    queryFn: () => api.listNotebooks(),
  });

  const createNotebook = async () => {
    const nb = await api.createNotebook("Untitled notebook");
    queryClient.invalidateQueries({ queryKey: ["notebooks"] });
    router.push(`/notebook/${nb.id}`);
  };

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-nb-bg">
        <Loader2 className="h-8 w-8 animate-spin text-nb-accent" />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-nb-bg">
      <header className="border-b border-nb-border-subtle bg-nb-surface">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-full bg-nb-accent-muted text-sm font-semibold text-nb-accent">
              M
            </div>
            <span className="font-medium text-nb-text">MiniNoteBook</span>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-6 py-8">
        <div className="mb-6 flex items-center justify-between">
          <h1 className="text-2xl font-normal text-nb-text">Recent notebooks</h1>
          <Button onClick={createNotebook}>
            <Plus className="mr-2 h-4 w-4" /> New notebook
          </Button>
        </div>

        {notebooks.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-nb-border bg-nb-surface p-12 text-center">
            <p className="text-nb-muted">No notebooks yet. Create your first one to get started.</p>
            <Button className="mt-4" onClick={createNotebook}>
              <Plus className="mr-2 h-4 w-4" /> Create notebook
            </Button>
          </div>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {notebooks.map((nb) => (
              <NotebookCard
                key={nb.id}
                notebook={nb}
                onRename={async (id, title) => {
                  await api.updateNotebook(id, { title });
                  queryClient.invalidateQueries({ queryKey: ["notebooks"] });
                }}
                onDuplicate={async (id) => {
                  await api.duplicateNotebook(id);
                  queryClient.invalidateQueries({ queryKey: ["notebooks"] });
                }}
                onDelete={async (id) => {
                  await api.deleteNotebook(id);
                  queryClient.invalidateQueries({ queryKey: ["notebooks"] });
                }}
              />
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
