import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { Brain, Loader2 } from "lucide-react";
import { useAuthStore } from "../../store/authStore";

function Shell({ children, title, sub }: { children: React.ReactNode; title: string; sub: string }) {
  return (
    <div className="min-h-screen bg-gradient-to-br from-indigo-50 to-slate-100 flex items-center justify-center px-4">
      <div className="w-full max-w-md">
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-14 h-14 bg-indigo-600 rounded-2xl mb-4">
            <Brain size={28} className="text-white" />
          </div>
          <h1 className="text-2xl font-bold text-gray-900">{title}</h1>
          <p className="text-sm text-gray-500 mt-1">{sub}</p>
        </div>
        <div className="bg-white rounded-2xl shadow-sm border border-gray-200 p-8">{children}</div>
      </div>
    </div>
  );
}

function Field({ label, ...props }: { label: string } & React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <div>
      <label className="block text-sm font-medium text-gray-700 mb-1">{label}</label>
      <input {...props} className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500" />
    </div>
  );
}

function ErrorBox({ msg }: { msg: string }) {
  return <div className="bg-red-50 border border-red-200 text-red-700 rounded-lg px-3 py-2 text-sm">{msg}</div>;
}

export function LoginPage() {
  const navigate = useNavigate();
  const { login, isLoading, error, clearError } = useAuthStore();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); clearError();
    try { await login(email, password); navigate("/"); } catch {}
  };

  return (
    <Shell title="Welcome back" sub="Sign in to your knowledge assistant">
      <form onSubmit={submit} className="space-y-4">
        {error && <ErrorBox msg={error} />}
        <Field label="Email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" />
        <Field label="Password" type="password" required value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" />
        <button type="submit" disabled={isLoading}
          className="w-full bg-indigo-600 hover:bg-indigo-700 disabled:bg-gray-300 text-white font-medium rounded-lg py-2.5 text-sm transition-colors flex items-center justify-center gap-2">
          {isLoading && <Loader2 size={16} className="animate-spin" />}
          {isLoading ? "Signing in…" : "Sign in"}
        </button>
        <p className="text-center text-sm text-gray-500">
          No account? <Link to="/register" className="text-indigo-600 hover:underline font-medium">Sign up</Link>
        </p>
      </form>
    </Shell>
  );
}

export function RegisterPage() {
  const navigate = useNavigate();
  const { register, isLoading, error, clearError } = useAuthStore();
  const [f, setF] = useState({ email: "", username: "", password: "", full_name: "" });
  const upd = (k: string) => (e: React.ChangeEvent<HTMLInputElement>) => setF((p) => ({ ...p, [k]: e.target.value }));

  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); clearError();
    try { await register(f); navigate("/"); } catch {}
  };

  return (
    <Shell title="Create an account" sub="Start building your personal knowledge base">
      <form onSubmit={submit} className="space-y-4">
        {error && <ErrorBox msg={typeof error === "string" ? error : JSON.stringify(error)} />}
        <Field label="Full name" value={f.full_name} onChange={upd("full_name")} placeholder="Jane Doe" />
        <Field label="Username" required value={f.username} onChange={upd("username")} placeholder="janedoe" minLength={3} />
        <Field label="Email" type="email" required value={f.email} onChange={upd("email")} placeholder="you@example.com" />
        <Field label="Password" type="password" required value={f.password} onChange={upd("password")} placeholder="Min. 8 characters" minLength={8} />
        <button type="submit" disabled={isLoading}
          className="w-full bg-indigo-600 hover:bg-indigo-700 disabled:bg-gray-300 text-white font-medium rounded-lg py-2.5 text-sm transition-colors flex items-center justify-center gap-2">
          {isLoading && <Loader2 size={16} className="animate-spin" />}
          {isLoading ? "Creating account…" : "Create account"}
        </button>
        <p className="text-center text-sm text-gray-500">
          Have an account? <Link to="/login" className="text-indigo-600 hover:underline font-medium">Sign in</Link>
        </p>
      </form>
    </Shell>
  );
}
