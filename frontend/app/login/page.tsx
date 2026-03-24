"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      if (mode === "register") {
        await api.auth.register(email, password, name);
      }
      const { access_token } = await api.auth.login(email, password);
      localStorage.setItem("matrix_token", access_token);
      router.push("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-background flex items-center justify-center">
      <div className="w-full max-w-sm">
        <div className="mb-8 text-center">
          <h1 className="font-display text-3xl font-bold text-text-primary">
            Matrix
          </h1>
          <p className="text-text-secondary text-sm mt-1">
            Financial Intelligence Platform
          </p>
        </div>

        <div className="border border-border rounded-lg p-6 bg-surface">
          <div className="flex mb-6 gap-1 bg-surface-2 rounded p-1">
            {(["login", "register"] as const).map((m) => (
              <button
                key={m}
                onClick={() => setMode(m)}
                className={`flex-1 py-1.5 rounded text-sm font-medium capitalize transition-all ${
                  mode === m
                    ? "bg-background text-text-primary shadow-sm"
                    : "text-text-secondary"
                }`}
              >
                {m}
              </button>
            ))}
          </div>

          <form onSubmit={submit} className="space-y-4">
            {mode === "register" && (
              <div>
                <label className="block text-xs text-text-secondary mb-1">
                  Name
                </label>
                <input
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  required
                  className="w-full border border-border rounded px-3 py-2 text-sm bg-background focus:outline-none focus:border-text-secondary"
                />
              </div>
            )}
            <div>
              <label className="block text-xs text-text-secondary mb-1">
                Email
              </label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                className="w-full border border-border rounded px-3 py-2 text-sm bg-background focus:outline-none focus:border-text-secondary"
              />
            </div>
            <div>
              <label className="block text-xs text-text-secondary mb-1">
                Password
              </label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                className="w-full border border-border rounded px-3 py-2 text-sm bg-background focus:outline-none focus:border-text-secondary"
              />
            </div>
            {error && <p className="text-negative text-xs">{error}</p>}
            <button
              type="submit"
              disabled={loading}
              className="w-full bg-accent text-white py-2 rounded text-sm font-medium hover:bg-opacity-90 disabled:opacity-50 transition-opacity"
            >
              {loading
                ? "..."
                : mode === "login"
                ? "Sign In"
                : "Create Account"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
