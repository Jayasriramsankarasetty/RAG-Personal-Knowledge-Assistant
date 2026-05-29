import { BrowserRouter, Routes, Route, Navigate, NavLink, useNavigate } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Brain, MessageSquare, FileText, LogOut, User, Database } from "lucide-react";
import { useAuthStore } from "./store/authStore";
import { useStats } from "./hooks/useStats";
import ChatPage from "./pages/Chat/ChatPage";
import DocumentsPage from "./pages/Documents/DocumentsPage";
import { LoginPage, RegisterPage } from "./pages/Auth/AuthPages";

const qc = new QueryClient({ defaultOptions: { queries: { retry: 1, staleTime: 30_000 } } });

function Guard({ children }: { children: React.ReactNode }) {
  return useAuthStore((s) => s.isAuthenticated) ? <>{children}</> : <Navigate to="/login" replace />;
}

function StatsBadge() {
  const { data } = useStats();
  if (!data) return null;
  return (
    <div className="mx-3 mb-2 px-3 py-2 bg-indigo-50 rounded-lg">
      <div className="flex items-center gap-1.5 mb-1.5">
        <Database size={11} className="text-indigo-500" />
        <span className="text-xs font-medium text-indigo-700">Knowledge Base</span>
      </div>
      <div className="grid grid-cols-2 gap-x-2 text-xs text-gray-500">
        <span>{data.documents.completed} docs</span>
        <span>{data.chunks_indexed} chunks</span>
        {data.documents.processing > 0 && (
          <span className="col-span-2 text-blue-500">
            {data.documents.processing} processing…
          </span>
        )}
        {data.documents.failed > 0 && (
          <span className="col-span-2 text-red-400">
            {data.documents.failed} failed
          </span>
        )}
      </div>
    </div>
  );
}

function Shell({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuthStore();
  const navigate = useNavigate();
  const nav = ({ isActive }: { isActive: boolean }) =>
    `flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
      isActive ? "bg-indigo-50 text-indigo-700" : "text-gray-600 hover:bg-gray-100"
    }`;
  return (
    <div className="flex h-screen bg-gray-50">
      <aside className="w-52 bg-white border-r border-gray-200 flex flex-col shrink-0">
        {/* Logo */}
        <div className="flex items-center gap-2.5 px-4 py-4 border-b border-gray-100">
          <div className="w-8 h-8 bg-indigo-600 rounded-lg flex items-center justify-center shrink-0">
            <Brain size={15} className="text-white" />
          </div>
          <span className="text-xs font-semibold text-gray-800 leading-tight">
            Knowledge<br />Assistant
          </span>
        </div>

        {/* Nav */}
        <nav className="flex-1 p-3 space-y-0.5">
          <NavLink to="/" end className={nav}>
            <MessageSquare size={15} /> Chat
          </NavLink>
          <NavLink to="/documents" className={nav}>
            <FileText size={15} /> Documents
          </NavLink>
        </nav>

        {/* Stats */}
        <StatsBadge />

        {/* User */}
        <div className="border-t border-gray-100 p-3 space-y-1">
          <div className="flex items-center gap-2 px-2 py-1.5">
            <div className="w-7 h-7 bg-indigo-100 rounded-full flex items-center justify-center shrink-0">
              <User size={13} className="text-indigo-600" />
            </div>
            <div className="min-w-0">
              <p className="text-xs font-medium text-gray-800 truncate">
                {user?.full_name || user?.username}
              </p>
              <p className="text-xs text-gray-400 truncate">{user?.email}</p>
            </div>
          </div>
          <button
            onClick={() => { logout(); navigate("/login"); }}
            className="flex items-center gap-2 w-full px-3 py-1.5 text-xs text-gray-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors"
          >
            <LogOut size={12} /> Sign out
          </button>
        </div>
      </aside>

      <main className="flex-1 flex flex-col overflow-hidden">{children}</main>
    </div>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={qc}>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/" element={<Guard><Shell><ChatPage /></Shell></Guard>} />
          <Route path="/documents" element={<Guard><Shell><DocumentsPage /></Shell></Guard>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
