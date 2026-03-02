export default function SignupPage() {
  return (
    <main className="min-h-screen grid place-items-center p-4">
      <form className="wa-card w-full max-w-md p-6 space-y-4">
        <h1 className="text-xl font-semibold">Create Account</h1>
        <input className="w-full rounded-md border border-slate-700 bg-slate-900 p-2" type="email" placeholder="Email" />
        <input className="w-full rounded-md border border-slate-700 bg-slate-900 p-2" type="password" placeholder="Password" />
        <button className="w-full rounded-md bg-emerald-600 p-2 font-medium">Sign Up</button>
      </form>
    </main>
  );
}
