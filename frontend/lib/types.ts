export interface User {
  id: string;
  email: string;
  name: string;
}

export interface Workspace {
  id: string;
  name: string;
  created_at: string;
}

export interface Document {
  id: string;
  filename: string;
  page_count: number;
  file_type: string;
  parsed_at: string | null;
  created_at: string;
}

export interface Question {
  id: string;
  label: string;
  tag: string | null;
  col_type: "numeric" | "percent" | "text" | "date" | "boolean";
  col_order: number;
  budget: number;
}

export type CellStatus =
  | "idle"
  | "running"
  | "resolved"
  | "not_found"
  | "error"
  | "flagged";

export interface Cell {
  id: string;
  doc_id: string;
  question_id: string;
  status: CellStatus;
  value: string | null;
  change: string | null;
  direction: "up" | "down" | "neutral" | null;
  label: string | null;
  page: number | null;
  excerpt: string | null;
  highlight: string | null;
  confidence: "LOW" | "MEDIUM" | "HIGH" | null;
  error_message: string | null;
  agent_trace: SSEEvent[];
  resolved_at: string | null;
}

export interface MatrixDocument {
  id: string;
  doc_id: string;
  row_order: number;
}

export interface Matrix {
  id: string;
  name: string;
  status: string;
  created_at: string;
  questions: Question[];
  matrix_documents: MatrixDocument[];
  cells: Cell[];
}

export interface SSEEvent {
  type: "THINK" | "TOOL_CALL" | "OBSERVATION" | "SYNTHESIS" | "DONE" | "ERROR";
  text: string;
  tool?: string;
  params?: Record<string, unknown>;
  result_summary?: string;
  cell_id: string;
  step_index: number;
  timestamp: string;
  result?: Record<string, unknown>;
}
