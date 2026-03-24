"use client";
import { X, Copy, RefreshCw } from "lucide-react";
import type { Cell, Question, Document, SSEEvent } from "@/lib/types";
import { cn } from "@/lib/utils";

interface Props {
  cell: Cell;
  question: Question;
  document: Document;
  onClose: () => void;
  onRegenerate: (cellId: string) => void;
}

const STEP_COLORS: Record<string, string> = {
  THINK: "text-amber-700 bg-amber-50 border-amber-200",
  TOOL_CALL: "text-blue-700 bg-blue-50 border-blue-200",
  OBSERVATION: "text-green-700 bg-green-50 border-green-200",
  SYNTHESIS: "text-purple-700 bg-purple-50 border-purple-200",
};

const CONFIDENCE_COLORS: Record<string, string> = {
  HIGH: "text-positive bg-green-50",
  MEDIUM: "text-neutral bg-blue-50",
  LOW: "text-negative bg-red-50",
};

export function CellInspector({
  cell,
  question,
  document,
  onClose,
  onRegenerate,
}: Props) {
  const steps = cell.agent_trace as SSEEvent[];

  return (
    <div className="w-96 border-l border-border flex flex-col bg-background shrink-0">
      {/* Header */}
      <div className="flex items-center justify-between p-4 border-b border-border">
        <div className="min-w-0 flex-1">
          <p className="text-xs text-text-secondary truncate">
            {document.filename}
          </p>
          <p className="text-sm font-medium text-text-primary truncate">
            {question.label}
          </p>
        </div>
        <button
          onClick={onClose}
          className="ml-2 p-1 hover:bg-surface rounded shrink-0"
        >
          <X size={16} className="text-text-secondary" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-5">
        {/* Answer */}
        {cell.value && (
          <div>
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-medium text-text-secondary uppercase tracking-wide">
                Answer
              </span>
              {cell.confidence && (
                <span
                  className={cn(
                    "text-xs px-1.5 py-0.5 rounded font-medium",
                    CONFIDENCE_COLORS[cell.confidence]
                  )}
                >
                  {cell.confidence}
                </span>
              )}
            </div>
            <p className="font-mono text-base font-medium text-text-primary">
              {cell.value}
            </p>
            {cell.label && (
              <p className="text-xs text-text-secondary mt-1">{cell.label}</p>
            )}
          </div>
        )}

        {/* Status messages */}
        {cell.status === "not_found" && (
          <div className="bg-amber-50 border border-amber-200 rounded-lg p-3">
            <p className="text-xs font-medium text-amber-700">Not Found</p>
            <p className="text-xs text-amber-600 mt-1">
              {cell.error_message || "No answer found in document."}
            </p>
          </div>
        )}
        {cell.status === "error" && (
          <div className="bg-red-50 border border-red-200 rounded-lg p-3">
            <p className="text-xs font-medium text-negative">Error</p>
            <p className="text-xs text-red-600 mt-1">{cell.error_message}</p>
          </div>
        )}

        {/* Citation */}
        {cell.excerpt && (
          <div>
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-medium text-text-secondary uppercase tracking-wide">
                Source
              </span>
              {cell.page && (
                <span className="font-mono text-xs text-text-tertiary">
                  p.{cell.page}
                </span>
              )}
            </div>
            <div className="bg-surface rounded-lg p-3 border border-border">
              <p className="font-mono text-xs text-text-primary leading-relaxed">
                {cell.highlight ? (
                  <>
                    {cell.excerpt.split(cell.highlight)[0]}
                    <mark className="bg-yellow-200 rounded px-0.5">
                      {cell.highlight}
                    </mark>
                    {cell.excerpt
                      .split(cell.highlight)
                      .slice(1)
                      .join(cell.highlight)}
                  </>
                ) : (
                  cell.excerpt
                )}
              </p>
            </div>
          </div>
        )}

        {/* Agent trace */}
        {steps.length > 0 && (
          <div>
            <span className="text-xs font-medium text-text-secondary uppercase tracking-wide">
              Reasoning Steps
            </span>
            <div className="mt-2 space-y-2">
              {steps.map((step, i) => (
                <div key={i} className="flex gap-2 items-start">
                  <span
                    className={cn(
                      "text-xs px-1.5 py-0.5 rounded font-mono border shrink-0 mt-0.5",
                      STEP_COLORS[step.type] ??
                        "text-text-secondary bg-surface border-border"
                    )}
                  >
                    {step.type}
                  </span>
                  <p className="text-xs text-text-secondary leading-relaxed">
                    {step.text}
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Actions */}
      <div className="border-t border-border p-3 flex gap-2">
        <button
          onClick={() => cell.value && navigator.clipboard.writeText(cell.value)}
          className="flex-1 flex items-center justify-center gap-1.5 text-xs text-text-secondary border border-border rounded py-1.5 hover:bg-surface transition-colors"
        >
          <Copy size={12} />
          Copy
        </button>
        <button
          onClick={() => onRegenerate(cell.id)}
          className="flex-1 flex items-center justify-center gap-1.5 text-xs text-text-secondary border border-border rounded py-1.5 hover:bg-surface transition-colors"
        >
          <RefreshCw size={12} />
          Regenerate
        </button>
      </div>
    </div>
  );
}
