"use client";
import { useState, useEffect, useCallback } from "react";
import { useRouter, useParams } from "next/navigation";
import { Plus, ChevronRight, FileText, Play, Download } from "lucide-react";
import { api } from "@/lib/api";
import type { Document, Matrix } from "@/lib/types";
import { MatrixGrid } from "@/components/grid/MatrixGrid";
import { DocumentPanel } from "@/components/sidebar/DocumentPanel";
import { AddColumnModal } from "@/components/modals/AddColumnModal";

export default function WorkspacePage() {
  const router = useRouter();
  const { workspaceId } = useParams<{ workspaceId: string }>();
  const [token, setToken] = useState<string | null>(null);
  const [documents, setDocuments] = useState<Document[]>([]);
  const [matrix, setMatrix] = useState<Matrix | null>(null);
  const [loading, setLoading] = useState(true);
  const [showAddColumn, setShowAddColumn] = useState(false);
  const [matrixName, setMatrixName] = useState("New Analysis");
  const [running, setRunning] = useState(false);

  useEffect(() => {
    const t = localStorage.getItem("matrix_token");
    if (!t) {
      router.push("/login");
      return;
    }
    setToken(t);
    setLoading(false);
  }, [router]);

  const handleDocumentUploaded = useCallback((doc: Document) => {
    setDocuments((prev) => [...prev, doc]);
  }, []);

  const handleAddColumn = useCallback(
    async (question: { label: string; col_type: string; budget: number }) => {
      if (!token || documents.length === 0) return;
      if (!matrix) {
        const m = await api.matrices.create(token, {
          workspace_id: workspaceId,
          name: matrixName,
          doc_ids: documents.map((d) => d.id),
          questions: [question],
        });
        setMatrix(m);
      } else {
        const updated = await api.matrices.addQuestion(token, matrix.id, question);
        setMatrix(updated);
      }
      setShowAddColumn(false);
    },
    [token, documents, matrix, workspaceId, matrixName]
  );

  const runAll = useCallback(async () => {
    if (!token || !matrix) return;
    setRunning(true);
    try {
      await api.matrices.run(token, matrix.id);
      const poll = setInterval(async () => {
        const updated = await api.matrices.get(token, matrix.id);
        setMatrix(updated);
        const allDone = updated.cells.every(
          (c) => !["idle", "running"].includes(c.status)
        );
        if (allDone) {
          clearInterval(poll);
          setRunning(false);
        }
      }, 2000);
    } catch {
      setRunning(false);
    }
  }, [token, matrix]);

  const exportCsv = useCallback(async () => {
    if (!token || !matrix) return;
    const res = await api.matrices.exportCsv(token, matrix.id);
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `matrix_${matrix.id}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }, [token, matrix]);

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <span className="text-text-secondary text-sm">Loading...</span>
      </div>
    );
  }

  const runningCells = matrix?.cells.filter((c) => c.status === "running").length ?? 0;
  const resolvedCells = matrix?.cells.filter((c) => c.status === "resolved").length ?? 0;
  const totalCells = matrix?.cells.length ?? 0;

  return (
    <div className="min-h-screen bg-background flex flex-col">
      {/* Top Nav */}
      <header className="h-12 border-b border-border flex items-center px-4 gap-3 shrink-0">
        <span className="font-display font-bold text-sm">Matrix</span>
        <ChevronRight size={14} className="text-text-tertiary" />
        <input
          type="text"
          value={matrixName}
          onChange={(e) => setMatrixName(e.target.value)}
          className="text-sm font-medium bg-transparent border-none outline-none text-text-primary hover:bg-surface rounded px-1 -mx-1"
        />
        <div className="flex-1" />
        <button
          onClick={() => {
            localStorage.removeItem("matrix_token");
            router.push("/login");
          }}
          className="text-xs text-text-tertiary hover:text-text-secondary"
        >
          Sign out
        </button>
      </header>

      {/* Grid Toolbar */}
      <div className="h-11 border-b border-border flex items-center px-4 gap-3 shrink-0 bg-surface">
        <div className="text-xs text-text-secondary">
          {totalCells > 0 ? (
            <span>
              {resolvedCells} resolved · {runningCells} running ·{" "}
              {totalCells - resolvedCells - runningCells} idle
            </span>
          ) : (
            <span>Upload documents and add questions to begin</span>
          )}
        </div>
        <div className="flex-1" />
        {matrix && (
          <>
            <button
              onClick={runAll}
              disabled={running || totalCells === 0}
              className="flex items-center gap-1.5 bg-accent text-white px-3 py-1.5 rounded text-xs font-medium hover:bg-opacity-90 disabled:opacity-50"
            >
              <Play size={12} />
              Run All
            </button>
            <button
              onClick={exportCsv}
              className="flex items-center gap-1.5 border border-border px-3 py-1.5 rounded text-xs font-medium text-text-secondary hover:text-text-primary hover:border-text-tertiary"
            >
              <Download size={12} />
              Export CSV
            </button>
          </>
        )}
      </div>

      {/* Main layout */}
      <div className="flex flex-1 overflow-hidden">
        {/* Left: Document Panel */}
        <DocumentPanel
          workspaceId={workspaceId}
          token={token!}
          documents={documents}
          onDocumentUploaded={handleDocumentUploaded}
        />

        {/* Center: Matrix Grid or empty state */}
        <div className="flex-1 overflow-auto">
          {matrix ? (
            <MatrixGrid
              matrix={matrix}
              documents={documents}
              token={token!}
              onAddColumn={() => setShowAddColumn(true)}
              onMatrixUpdated={setMatrix}
            />
          ) : (
            <div className="flex flex-col items-center justify-center h-full gap-4 text-center p-8">
              <FileText size={40} className="text-text-tertiary" />
              <div>
                <p className="text-text-secondary text-sm font-medium">
                  No matrix yet
                </p>
                <p className="text-text-tertiary text-xs mt-1">
                  Upload documents from the left panel, then add a question column.
                </p>
              </div>
              <button
                onClick={() => setShowAddColumn(true)}
                disabled={documents.length === 0}
                className="flex items-center gap-2 bg-accent text-white px-4 py-2 rounded text-sm font-medium hover:bg-opacity-90 disabled:opacity-40"
              >
                <Plus size={14} />
                Add First Question
              </button>
            </div>
          )}
        </div>
      </div>

      {showAddColumn && (
        <AddColumnModal
          onClose={() => setShowAddColumn(false)}
          onAdd={handleAddColumn}
        />
      )}
    </div>
  );
}
