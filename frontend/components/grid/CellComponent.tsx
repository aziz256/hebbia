"use client";
import { cn } from "@/lib/utils";
import type { Cell } from "@/lib/types";

interface Props {
  cell: Cell;
  onClick: () => void;
  onRun: () => void;
}

export function CellComponent({ cell, onClick, onRun }: Props) {
  if (cell.status === "idle") {
    return (
      <button
        onClick={onRun}
        title="Click to run"
        className="w-full h-full flex items-center justify-center bg-surface-2 hover:bg-border cursor-pointer transition-colors group"
        style={{ minHeight: 72 }}
      >
        <span className="text-sm text-text-tertiary group-hover:text-text-secondary">
          —
        </span>
      </button>
    );
  }

  if (cell.status === "running") {
    return (
      <div
        className="cell-shimmer w-full h-full flex items-end p-2"
        style={{ minHeight: 72 }}
      >
        <span className="text-xs text-text-tertiary font-mono animate-pulse">
          Processing...
        </span>
      </div>
    );
  }

  if (cell.status === "not_found") {
    return (
      <button
        onClick={onClick}
        className="w-full h-full flex flex-col justify-center p-2 bg-amber-50 hover:bg-amber-100 transition-colors cursor-pointer text-left"
        style={{ minHeight: 72 }}
      >
        <span className="text-xs font-medium text-amber-700">Not found</span>
        <span className="text-xs text-amber-600 mt-0.5 line-clamp-2">
          {cell.error_message || "No answer found"}
        </span>
      </button>
    );
  }

  if (cell.status === "error") {
    return (
      <button
        onClick={onClick}
        className="w-full h-full flex flex-col justify-center p-2 bg-red-50 hover:bg-red-100 transition-colors cursor-pointer text-left"
        style={{ minHeight: 72 }}
      >
        <span className="text-xs font-medium text-negative">Error</span>
        <span className="text-xs text-red-500 mt-0.5 line-clamp-2">
          {cell.error_message}
        </span>
      </button>
    );
  }

  // Resolved
  const directionIcon =
    cell.direction === "up" ? "▲" : cell.direction === "down" ? "▼" : "●";
  const directionColor =
    cell.direction === "up"
      ? "text-positive"
      : cell.direction === "down"
      ? "text-negative"
      : "text-neutral";

  return (
    <button
      onClick={onClick}
      className="w-full h-full flex flex-col justify-between p-2 bg-background hover:bg-surface cursor-pointer text-left transition-colors"
      style={{ minHeight: 72 }}
    >
      <div className="flex items-start justify-between w-full gap-1">
        {cell.change && (
          <span
            className={cn(
              "text-xs font-mono font-medium shrink-0",
              directionColor
            )}
          >
            {directionIcon} {cell.change}
          </span>
        )}
        {cell.page && (
          <span className="text-xs font-mono text-text-tertiary ml-auto">
            p.{cell.page}
          </span>
        )}
      </div>
      <div className="mt-auto">
        <p className="font-mono text-sm font-medium text-text-primary truncate">
          {cell.value}
        </p>
        {cell.label && (
          <p
            className="text-text-secondary truncate mt-0.5"
            style={{ fontSize: 11 }}
          >
            {cell.label}
          </p>
        )}
      </div>
    </button>
  );
}
