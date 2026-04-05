"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import { getSupabaseBrowserClient, hasSupabaseBrowserEnv } from "@/lib/supabase-browser";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    if (!hasSupabaseBrowserEnv()) {
      setError("Missing Supabase env. Set NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY.");
      return;
    }

    setIsLoading(true);
    try {
      const supabase = getSupabaseBrowserClient();
      const { error: signInError } = await supabase.auth.signInWithPassword({ email, password });
      if (signInError) {
        setError(signInError.message);
        return;
      }
      router.push("/dashboard");
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <main className="wa-auth-shell">
      <div className="wa-auth-card">
        <section className="wa-auth-hero">
          <div className="relative z-10">
            <div className="wa-kicker">Intelligent Concierge</div>
            <p className="wa-section-label mt-8">WealthAI</p>
            <h1 className="max-w-xl text-5xl font-semibold leading-[1.05]">Institutional signal design for personal capital.</h1>
            <p className="mt-5 max-w-xl text-base wa-copy-muted">
              Step into a quieter investing workspace where portfolio data, market context, and AI reasoning feel editorial instead of noisy.
            </p>

            <div className="mt-8 grid gap-3 sm:grid-cols-3">
              {[
                ["Context-aware", "Chat follows holdings, signals, and your active symbol context."],
                ["Evidence-first", "News, market snapshots, and options data stay connected to citations."],
                ["Precision UX", "Dense data and calm visual hierarchy tuned for decision-making."]
              ].map(([title, copy]) => (
                <div key={title} className="rounded-2xl bg-[rgba(6,14,32,0.3)] p-4">
                  <p className="text-sm font-semibold">{title}</p>
                  <p className="mt-2 text-sm text-slate-400">{copy}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <form className="wa-card wa-auth-form" onSubmit={onSubmit}>
          <p className="wa-section-label">Secure Access</p>
          <h2 className="text-3xl font-semibold">Sign in to your workspace</h2>
          <p className="mt-3 text-sm wa-copy-muted">Use your WealthAI email and password to continue into the portfolio dashboard.</p>

          <div className="mt-8 space-y-4">
            <input
              className="wa-input"
              type="email"
              placeholder="Email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
            />
            <input
              className="wa-input"
              type="password"
              placeholder="Password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />
          </div>

          {error ? <p className="mt-4 text-sm text-rose-300">{error}</p> : null}

          <button className="wa-button-primary mt-6 w-full px-4 py-3 text-sm" disabled={isLoading}>
            {isLoading ? "Signing in..." : "Enter Dashboard"}
          </button>

          <p className="mt-6 text-sm wa-copy-muted">
            No account yet?{" "}
            <Link href="/auth/signup" className="font-semibold text-cyan-200">
              Create one
            </Link>
          </p>
        </form>
      </div>
    </main>
  );
}
