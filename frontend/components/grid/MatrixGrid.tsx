"use client";
import { useState, useCallback } from "react";
import {
  useReactTable,
  getCoreRowModel,
  flexRender,
  createColumnHelper,
} from "@tanstack/react-table";
import { Plus } from "lucide-react";
import type { Matrix, Cell, Document, SSEEvent } from "@/lib/types";
import { CellComponent } from "./CellComponent";
import { CellInspector } from "../sidebar/CellInspector";
import { api } from "@/lib/api";

interface Props {
  matrix: Matrix;
  documents: Document[];
  token: string;
  onAddColumn: () => void;
  onMatrixUpdated: (matrix: Matrix) => void;
}

interface RowData {
  docId: string;
  docFilename: string;
  docFileType: string;
  cells: Record<string, Cell>;
}

const columnHelper = createColumnHelper<RowData>();

export function MatrixGrid({
  matrix,
  documents,
  token,
  onAddColumn,
  onMatrixUpdated,
}: Props) {
  const [selectedCell, setSelectedCell] = useState<Cell | null>(null);

  // Build a doc map from the passed documents array, falling back to matrix_documents
  const docMap = new Map(documents.map((d) => [d.id, d]));

  const cellMap = new Map(
    matrix.cells.map((c) => [`${c.doc_id}:${c.question_id}`, c])
  );

  // Build rows from matrix_documents (ordered)
  const rowData: RowData[] = matrix.matrix_documents.map((md) => {
    const doc = docMap.get(md.doc_id);
    return {
      docId: md.doc_id,
      docFilename: doc?.filename ?? `Doc ${md.doc_id.slice(0, 8)}`,
      docFileType: doc?.file_type ?? ".pdf",
      cells: Object.fromEntries(
        matrix.questions
          .map((q) => [q.id, cellMap.get(`${md.doc_id}:${q.id}`)])
          .filter((e): e is [string, Cell] => !!e[1])
      ),
    };
  });

  const handleRunCell = useCallback(
    async (cellId: string) => {
      await api.cells.run(token, cellId);
      const poll = setInterval(async () => {
        const updated = await api.matrices.get(token, matrix.id);
        onMatrixUpdated(updated);
        const cell = updated.cells.find((c) => c.id === cellId);
        if (cell && !["idle", "running"].includes(cell.status)) {
          clearInterval(poll);
          if (selectedCell?.id === cellId) {
            setSelectedCell(cell);
          }
        }
      }, 1500);
    },
    [token, matrix.id, onMatrixUpdated, selectedCell]
  );

  const columns = [
    // Frozen document column
    columnHelper.accessor("docFilename", {
      id: "document",
      header: () => (
        <div className="px-3 py-2 text-left">
          <span className="text-xs font-medium text-text-secondary">
            Document
          </span>
        </div>
      ),
      cell: (info) => (
        <div className="px-3 py-2 bg-surface h-full">
          <p className="text-xs font-medium text-text-primary truncate w-44">
            {info.getValue()}
          </p>
          <p className="text-xs text-text-tertiary font-mono">
            {info.row.original.docFileType}
          </p>
        </div>
      ),
      size: 220,
    }),
    // Question columns
    ...matrix.questions.map((question) =>
      columnHelper.accessor((row) => row.cells[question.id], {
        id: question.id,
        header: () => (
          <div className="px-3 py-2 text-left">
            <p className="text-xs font-medium text-text-primary truncate">
              {question.label}
            </p>
            {question.tag && (
              <p className="text-xs text-text-tertiary">{question.tag}</p>
            )}
          </div>
        ),
        cell: (info) => {
          const cell = info.getValue();
          if (!cell)
            return (
              <div
                className="w-full h-full bg-surface-2"
                style={{ minHeight: 72 }}
              />
            );
          return (
            <CellComponent
              cell={cell}
              onClick={() => setSelectedCell(cell)}
              onRun={() => handleRunCell(cell.id)}
            />
          );
        },
        size: 220,
      })
    ),
  ];

  const table = useReactTable({
    data: rowData,
    columns,
    getCoreRowModel: getCoreRowModel(),
    columnResizeMode: "onChange",
  });

  const selectedQuestion = matrix.questions.find(
    (q) => q.id === selectedCell?.question_id
  );
  const selectedDoc =
    docMap.get(selectedCell?.doc_id ?? "") ??
    (selectedCell
      ? {
          id: selectedCell.doc_id,
          filename: `Doc ${selectedCell.doc_id.slice(0, 8)}`,
          page_count: 0,
          file_type: ".pdf",
          parsed_at: null,
          created_at: "",
        }
      : null);

  return (
    <div className="flex h-full">
      {/* Grid */}
      <div className="flex-1 overflow-auto">
        <table className="border-collapse" style={{ tableLayout: "fixed" }}>
          <thead>
            {table.getHeaderGroups().map((headerGroup) => (
              <tr
                key={headerGroup.id}
                className="border-b border-border sticky top-0 bg-surface z-10"
              >
                {headerGroup.headers.map((header) => (
                  <th
                    key={header.id}
                    className="border-r border-border"
                    style={{ width: header.getSize() }}
                  >
                    {flexRender(
                      header.column.columnDef.header,
                      header.getContext()
                    )}
                  </th>
                ))}
                {/* Add column */}
                <th className="w-36 border-r border-border px-3 py-2 text-left">
                  <button
                    onClick={onAddColumn}
                    className="flex items-center gap-1 text-xs text-text-tertiary hover:text-text-secondary transition-colors"
                  >
                    <Plus size={12} />
                    Add column
                  </button>
                </th>
              </tr>
            ))}
          </thead>
          <tbody>
            {table.getRowModel().rows.map((row) => (
              <tr
                key={row.id}
                className="border-b border-border hover:bg-surface/50"
              >
                {row.getVisibleCells().map((cell) => (
                  <td
                    key={cell.id}
                    className="border-r border-border p-0"
                    style={{ width: cell.column.getSize(), height: 72 }}
                  >
                    {flexRender(cell.column.columnDef.cell, cell.getContext())}
                  </td>
                ))}
                <td className="border-r border-border" />
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Cell Inspector */}
      {selectedCell && selectedQuestion && selectedDoc && (
        <CellInspector
          cell={selectedCell}
          question={selectedQuestion}
          document={selectedDoc}
          onClose={() => setSelectedCell(null)}
          onRegenerate={handleRunCell}
        />
      )}
    </div>
  );
}
