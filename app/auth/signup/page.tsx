"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import { getSupabaseBrowserClient, hasSupabaseBrowserEnv } from "@/lib/supabase-browser";

export default function SignupPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setMessage(null);

    if (!hasSupabaseBrowserEnv()) {
      setError("Missing Supabase env. Set NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY.");
      return;
    }

    setIsLoading(true);
    try {
      const supabase = getSupabaseBrowserClient();
      const { data, error: signUpError } = await supabase.auth.signUp({ email, password });
      if (signUpError) {
        setError(signUpError.message);
        return;
      }

      if (data.session) {
        router.push("/dashboard");
        return;
      }

      setMessage("Account created. Check your email for confirmation before signing in.");
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <main className="wa-auth-shell">
      <div className="wa-auth-card">
        <section className="wa-auth-hero">
          <div className="relative z-10">
            <div className="wa-kicker">Portfolio Operating System</div>
            <p className="wa-section-label mt-8">WealthAI</p>
            <h1 className="max-w-xl text-5xl font-semibold leading-[1.05]">Build the workspace before you move the capital.</h1>
            <p className="mt-5 max-w-xl text-base wa-copy-muted">
              Create your account to bring holdings, CSV imports, strategist conversations, and market evidence into one controlled environment.
            </p>

            <div className="mt-8 grid gap-3 sm:grid-cols-3">
              {[
                ["Custom auth", "Email/password access stays branded and local to the product."],
                ["Portfolio import", "Manual entries and CSV uploads fit the same dashboard flow."],
                ["Strategist ready", "The right-side AI panel is built for evidence-backed dialogue."]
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
          <p className="wa-section-label">Create Access</p>
          <h2 className="text-3xl font-semibold">Open your WealthAI account</h2>
          <p className="mt-3 text-sm wa-copy-muted">Start with email/password access now. You can connect more flows after the core workspace is live.</p>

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
              minLength={8}
              required
            />
          </div>

          {error ? <p className="mt-4 text-sm text-rose-300">{error}</p> : null}
          {message ? <p className="mt-4 text-sm text-emerald-300">{message}</p> : null}

          <button className="wa-button-primary mt-6 w-full px-4 py-3 text-sm" disabled={isLoading}>
            {isLoading ? "Creating account..." : "Create Account"}
          </button>

          <p className="mt-6 text-sm wa-copy-muted">
            Already have an account?{" "}
            <Link href="/auth/login" className="font-semibold text-cyan-200">
              Sign in
            </Link>
          </p>
        </form>
      </div>
    </main>
  );
}
