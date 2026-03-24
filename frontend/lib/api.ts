import type { Matrix, Cell, Workspace, Document, User } from "./types";

const BACKEND =
  process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000";

async function apiFetch<T>(
  path: string,
  options: RequestInit & { token?: string } = {}
): Promise<T> {
  const { token, ...fetchOptions } = options;
  const headers: Record<string, string> = {
    ...(fetchOptions.headers as Record<string, string>),
  };

  // Don't set Content-Type for FormData — browser sets it with boundary
  if (!(fetchOptions.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }

  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${BACKEND}${path}`, { ...fetchOptions, headers });
  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || "Request failed");
  }
  return res.json();
}

export const api = {
  auth: {
    login: (email: string, password: string) =>
      apiFetch<{ access_token: string }>("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      }),
    register: (email: string, password: string, name: string) =>
      apiFetch<User>("/api/auth/register", {
        method: "POST",
        body: JSON.stringify({ email, password, name }),
      }),
    me: (token: string) => apiFetch<User>("/api/auth/me", { token }),
  },

  workspaces: {
    list: (token: string) => apiFetch<Workspace[]>("/api/workspaces", { token }),
    create: (token: string, name: string) =>
      apiFetch<Workspace>("/api/workspaces", {
        method: "POST",
        token,
        body: JSON.stringify({ name }),
      }),
  },

  documents: {
    upload: (token: string, workspaceId: string, file: File): Promise<Document> => {
      const form = new FormData();
      form.append("file", file);
      return fetch(
        `${BACKEND}/api/documents/upload?workspace_id=${workspaceId}`,
        {
          method: "POST",
          headers: { Authorization: `Bearer ${token}` },
          body: form,
        }
      ).then((r) => {
        if (!r.ok) throw new Error("Upload failed");
        return r.json();
      });
    },
  },

  matrices: {
    create: (
      token: string,
      payload: {
        workspace_id: string;
        name: string;
        doc_ids: string[];
        questions: { label: string; col_type: string; budget: number }[];
      }
    ) => apiFetch<Matrix>("/api/matrices", { method: "POST", token, body: JSON.stringify(payload) }),

    get: (token: string, matrixId: string) =>
      apiFetch<Matrix>(`/api/matrices/${matrixId}`, { token }),

    run: (token: string, matrixId: string) =>
      apiFetch<{ dispatched: number }>(`/api/matrices/${matrixId}/run`, {
        method: "POST",
        token,
      }),

    addQuestion: (
      token: string,
      matrixId: string,
      question: { label: string; col_type: string; budget: number }
    ) =>
      apiFetch<Matrix>(`/api/matrices/${matrixId}/questions`, {
        method: "POST",
        token,
        body: JSON.stringify(question),
      }),

    exportCsv: (token: string, matrixId: string) =>
      fetch(`${BACKEND}/api/matrices/${matrixId}/export/csv`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
      }),
  },

  cells: {
    run: (token: string, cellId: string) =>
      apiFetch<{ cell_id: string; status: string }>(`/api/cells/${cellId}/run`, {
        method: "POST",
        token,
      }),
    get: (token: string, cellId: string) =>
      apiFetch<Cell>(`/api/cells/${cellId}`, { token }),
  },
};
