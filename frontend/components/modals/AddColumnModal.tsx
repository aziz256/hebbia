"use client";
import { useState } from "react";
import { X, Loader2, AlertCircle } from "lucide-react";

const TEMPLATES = [
  { label: "Net Banking Income / Revenue", tag: "NBI · Annual", col_type: "numeric" },
  { label: "Net Income", tag: "P&L · Annual", col_type: "numeric" },
  { label: "Return on Tangible Equity (ROTE)", tag: "Profitability", col_type: "percent" },
  { label: "Cost-to-Income Ratio", tag: "Efficiency", col_type: "percent" },
  { label: "CET1 Ratio", tag: "Capital", col_type: "percent" },
  { label: "Cost of Risk", tag: "Credit", col_type: "numeric" },
  { label: "EPS (Earnings Per Share)", tag: "Per Share", col_type: "numeric" },
  { label: "Guidance / Outlook", tag: "Forward", col_type: "text" },
  { label: "EBITDA", tag: "M&A", col_type: "numeric" },
  { label: "Total Leverage Covenant", tag: "Credit Agreement", col_type: "numeric" },
];

interface Props {
  onClose: () => void;
  // onAdd returns a promise — modal owns the loading + error state
  onAdd: (question: { label: string; col_type: string; budget: number }) => Promise<void>;
}

export function AddColumnModal({ onClose, onAdd }: Props) {
  const [label, setLabel] = useState("");
  const [colType, setColType] = useState("text");
  const [budget, setBudget] = useState(5);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async () => {
    if (!label.trim() || loading) return;
    setError(null);
    setLoading(true);
    try {
      await onAdd({ label: label.trim(), col_type: colType, budget });
      // onAdd resolves → parent closed the modal
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to add column. Try again.");
      setLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) submit();
    if (e.key === "Escape") onClose();
  };

  return (
    // Overlay — clicking backdrop closes modal (always, even while loading)
    <div
      className="fixed inset-0 bg-black/30 flex items-center justify-center z-50 p-4"
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div className="bg-background border border-border rounded-lg w-full max-w-md shadow-xl">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b border-border">
          <h2 className="font-medium text-sm text-text-primary">
            Add Question Column
          </h2>
          {/* X always closes — never blocked */}
          <button
            onClick={onClose}
            className="p-1 hover:bg-surface rounded"
          >
            <X size={16} className="text-text-secondary" />
          </button>
        </div>

        <div className="p-4 space-y-4">
          {/* Question input */}
          <div>
            <label className="block text-xs text-text-secondary mb-1">
              Question
            </label>
            <textarea
              value={label}
              onChange={(e) => setLabel(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="What is the net banking income for this period?"
              className="w-full border border-border rounded px-3 py-2 text-sm bg-background focus:outline-none focus:border-text-secondary resize-none"
              rows={3}
              autoFocus
              disabled={loading}
            />
          </div>

          {/* Templates */}
          <div>
            <label className="block text-xs text-text-secondary mb-2">
              Quick templates
            </label>
            <div className="flex flex-wrap gap-1.5">
              {TEMPLATES.map((t) => (
                <button
                  key={t.label}
                  disabled={loading}
                  onClick={() => { setLabel(t.label); setColType(t.col_type); }}
                  className="text-xs border border-border rounded px-2 py-1 hover:bg-surface hover:border-text-tertiary transition-colors disabled:opacity-50"
                >
                  {t.tag}
                </button>
              ))}
            </div>
          </div>

          {/* Column type + Budget */}
          <div className="flex gap-3">
            <div className="flex-1">
              <label className="block text-xs text-text-secondary mb-1">
                Column type
              </label>
              <select
                value={colType}
                onChange={(e) => setColType(e.target.value)}
                disabled={loading}
                className="w-full border border-border rounded px-2 py-1.5 text-sm bg-background focus:outline-none disabled:opacity-50"
              >
                <option value="text">Text</option>
                <option value="numeric">Numeric</option>
                <option value="percent">Percent</option>
                <option value="date">Date</option>
                <option value="boolean">Boolean</option>
              </select>
            </div>
            <div>
              <label className="block text-xs text-text-secondary mb-1">
                Tool budget
              </label>
              <select
                value={budget}
                onChange={(e) => setBudget(Number(e.target.value))}
                disabled={loading}
                className="border border-border rounded px-2 py-1.5 text-sm bg-background focus:outline-none disabled:opacity-50"
              >
                <option value={3}>3 calls</option>
                <option value={5}>5 calls</option>
                <option value={10}>10 calls</option>
              </select>
            </div>
          </div>

          {/* Error message */}
          {error && (
            <div className="flex items-start gap-2 bg-red-50 border border-red-200 rounded-lg px-3 py-2">
              <AlertCircle size={14} className="text-negative shrink-0 mt-0.5" />
              <p className="text-xs text-negative">{error}</p>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex gap-2 p-4 border-t border-border">
          <button
            onClick={onClose}
            disabled={loading}
            className="flex-1 border border-border rounded py-2 text-sm text-text-secondary hover:bg-surface transition-colors disabled:opacity-40"
          >
            Cancel
          </button>
          <button
            onClick={submit}
            disabled={!label.trim() || loading}
            className="flex-1 bg-accent text-white rounded py-2 text-sm font-medium hover:bg-opacity-90 disabled:opacity-50 transition-opacity flex items-center justify-center gap-2"
          >
            {loading && <Loader2 size={13} className="animate-spin" />}
            {loading ? "Adding..." : "Add Column"}
          </button>
        </div>
      </div>
    </div>
  );
}
