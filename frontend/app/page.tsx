"use client";
import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Plus, FileText, Clock } from "lucide-react";
import { api } from "@/lib/api";
import type { Workspace } from "@/lib/types";

export default function HomePage() {
  const router = useRouter();
  const [token, setToken] = useState<string | null>(null);
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [loading, setLoading] = useState(true);
  const [newWsName, setNewWsName] = useState("");
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    const t = localStorage.getItem("matrix_token");
    if (!t) {
      router.push("/login");
      return;
    }
    setToken(t);
    api.workspaces
      .list(t)
      .then(setWorkspaces)
      .finally(() => setLoading(false));
  }, [router]);

  const createWorkspace = async () => {
    if (!token || !newWsName.trim()) return;
    setCreating(true);
    try {
      const ws = await api.workspaces.create(token, newWsName.trim());
      setWorkspaces((prev) => [...prev, ws]);
      setNewWsName("");
    } finally {
      setCreating(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center">
        <div className="text-text-secondary text-sm">Loading...</div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background">
      {/* Top Nav */}
      <header className="h-12 border-b border-border flex items-center px-6 gap-4">
        <span className="font-display font-bold text-lg tracking-tight">
          Matrix
        </span>
        <div className="flex-1" />
        <button
          onClick={() => {
            localStorage.removeItem("matrix_token");
            router.push("/login");
          }}
          className="text-sm text-text-secondary hover:text-text-primary transition-colors"
        >
          Sign out
        </button>
      </header>

      <main className="max-w-6xl mx-auto px-6 py-10">
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="font-display text-3xl font-bold text-text-primary">
              Workspaces
            </h1>
            <p className="text-text-secondary text-sm mt-1">
              Select a workspace or create a new one to get started.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <input
              type="text"
              placeholder="New workspace name..."
              value={newWsName}
              onChange={(e) => setNewWsName(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && createWorkspace()}
              className="border border-border rounded px-3 py-1.5 text-sm bg-surface focus:outline-none focus:border-text-secondary w-52"
            />
            <button
              onClick={createWorkspace}
              disabled={creating || !newWsName.trim()}
              className="flex items-center gap-1.5 bg-accent text-white px-3 py-1.5 rounded text-sm font-medium hover:bg-opacity-90 disabled:opacity-50 transition-opacity"
            >
              <Plus size={14} />
              Create
            </button>
          </div>
        </div>

        {workspaces.length === 0 ? (
          <div className="border border-dashed border-border rounded-lg p-16 text-center">
            <FileText size={32} className="mx-auto text-text-tertiary mb-3" />
            <p className="text-text-secondary text-sm">
              No workspaces yet. Create one above to get started.
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {workspaces.map((ws) => (
              <Link
                key={ws.id}
                href={`/workspace/${ws.id}`}
                className="block border border-border rounded-lg p-5 hover:border-text-tertiary hover:bg-surface transition-all group"
              >
                <div className="flex items-start justify-between mb-4">
                  <div className="w-8 h-8 bg-surface-2 rounded flex items-center justify-center">
                    <FileText size={16} className="text-text-secondary" />
                  </div>
                </div>
                <h3 className="font-medium text-text-primary text-sm mb-1 group-hover:text-accent">
                  {ws.name}
                </h3>
                <p className="text-text-tertiary text-xs flex items-center gap-1">
                  <Clock size={11} />
                  {new Date(ws.created_at).toLocaleDateString()}
                </p>
              </Link>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
