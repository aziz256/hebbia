"use client";
import { useCallback, useState } from "react";
import { useDropzone } from "react-dropzone";
import { FileText, Upload, Loader2, AlertCircle, CheckCircle2 } from "lucide-react";
import { api } from "@/lib/api";
import type { Document } from "@/lib/types";
import { cn, fileTypeColor } from "@/lib/utils";

interface UploadingFile {
  name: string;
  status: "uploading" | "done" | "error";
  error?: string;
}

interface Props {
  workspaceId: string;
  token: string;
  documents: Document[];
  onDocumentUploaded: (doc: Document) => void;
}

export function DocumentPanel({
  workspaceId,
  token,
  documents,
  onDocumentUploaded,
}: Props) {
  const [uploading, setUploading] = useState<UploadingFile[]>([]);

  const onDrop = useCallback(
    async (acceptedFiles: File[]) => {
      // Add all files to the uploading list immediately
      const newEntries: UploadingFile[] = acceptedFiles.map((f) => ({
        name: f.name,
        status: "uploading",
      }));
      setUploading((prev) => [...prev, ...newEntries]);

      for (const file of acceptedFiles) {
        try {
          const doc = await api.documents.upload(token, workspaceId, file);
          setUploading((prev) =>
            prev.map((u) =>
              u.name === file.name ? { ...u, status: "done" } : u
            )
          );
          if (doc.id) onDocumentUploaded(doc);
        } catch (e) {
          setUploading((prev) =>
            prev.map((u) =>
              u.name === file.name
                ? { ...u, status: "error", error: "Upload failed" }
                : u
            )
          );
        }
      }

      // Clear done/error entries after 3 seconds
      setTimeout(() => {
        setUploading((prev) => prev.filter((u) => u.status === "uploading"));
      }, 3000);
    },
    [token, workspaceId, onDocumentUploaded]
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      "application/pdf": [".pdf"],
      "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": [".xlsx"],
      "text/csv": [".csv"],
      "text/plain": [".txt"],
    },
    maxSize: 200 * 1024 * 1024,
  });

  const isUploading = uploading.some((u) => u.status === "uploading");

  return (
    <div className="w-64 border-r border-border flex flex-col shrink-0 bg-surface">
      {/* Header */}
      <div className="h-10 flex items-center px-3 gap-2 border-b border-border">
        <span className="text-xs font-medium text-text-primary">Documents</span>
        <span className="text-xs text-text-tertiary bg-surface-2 px-1.5 py-0.5 rounded-full">
          {documents.length}
        </span>
        {isUploading && (
          <Loader2 size={12} className="ml-auto text-text-tertiary animate-spin" />
        )}
      </div>

      {/* Document list */}
      <div className="flex-1 overflow-y-auto py-1">
        {documents.length === 0 && uploading.length === 0 && (
          <div className="px-3 py-4 text-center">
            <p className="text-xs text-text-tertiary">
              Drop files below to add documents
            </p>
          </div>
        )}

        {/* Uploading entries */}
        {uploading.map((u, i) => (
          <div key={`${u.name}-${i}`} className="flex items-center gap-2 px-3 py-2">
            {u.status === "uploading" && (
              <Loader2 size={14} className="shrink-0 text-text-tertiary animate-spin" />
            )}
            {u.status === "done" && (
              <CheckCircle2 size={14} className="shrink-0 text-positive" />
            )}
            {u.status === "error" && (
              <AlertCircle size={14} className="shrink-0 text-negative" />
            )}
            <div className="flex-1 min-w-0">
              <p className="text-xs text-text-primary truncate">{u.name}</p>
              <p className="text-xs font-mono" style={{
                color: u.status === "uploading" ? "var(--text-tertiary)"
                  : u.status === "done" ? "var(--positive)"
                  : "var(--negative)"
              }}>
                {u.status === "uploading" ? "Uploading..." : u.status === "done" ? "Done" : u.error}
              </p>
            </div>
          </div>
        ))}

        {/* Uploaded documents */}
        {documents.map((doc) => (
          <div
            key={doc.id}
            className="flex items-center gap-2 px-3 py-2 hover:bg-surface-2 group"
          >
            <FileText
              size={14}
              className={cn("shrink-0", fileTypeColor(doc.file_type))}
            />
            <div className="flex-1 min-w-0">
              <p className="text-xs text-text-primary truncate">{doc.filename}</p>
              <p className="text-xs text-text-tertiary font-mono">
                {doc.page_count > 0 ? `${doc.page_count}p` : "Parsing..."}
              </p>
            </div>
          </div>
        ))}
      </div>

      {/* Drop zone */}
      <div
        {...getRootProps()}
        className={cn(
          "m-2 border-2 border-dashed rounded-lg p-4 cursor-pointer transition-colors text-center",
          isDragActive
            ? "border-accent bg-surface-2"
            : isUploading
            ? "border-border opacity-60 pointer-events-none"
            : "border-border hover:border-text-tertiary"
        )}
      >
        <input {...getInputProps()} />
        {isUploading ? (
          <>
            <Loader2 size={16} className="mx-auto mb-1 text-text-tertiary animate-spin" />
            <p className="text-xs text-text-tertiary">Uploading...</p>
          </>
        ) : (
          <>
            <Upload size={16} className="mx-auto mb-1 text-text-tertiary" />
            <p className="text-xs text-text-tertiary">
              {isDragActive ? "Drop here" : "Upload PDF, XLSX, CSV"}
            </p>
          </>
        )}
      </div>
    </div>
  );
}
