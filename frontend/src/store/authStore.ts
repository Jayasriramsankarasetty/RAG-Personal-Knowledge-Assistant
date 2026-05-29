import { create } from "zustand";
import { persist } from "zustand/middleware";
import { authApi } from "../services/api";

interface User { id: number; email: string; username: string; full_name?: string; is_active: boolean; }

interface AuthState {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  error: string | null;
  login: (email: string, password: string) => Promise<void>;
  register: (d: { email: string; username: string; password: string; full_name?: string }) => Promise<void>;
  logout: () => void;
  clearError: () => void;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      user: null, isAuthenticated: false, isLoading: false, error: null,
      login: async (email, password) => {
        set({ isLoading: true, error: null });
        try {
          const { data } = await authApi.login({ email, password });
          localStorage.setItem("access_token", data.access_token);
          localStorage.setItem("refresh_token", data.refresh_token);
          set({ user: data.user, isAuthenticated: true, isLoading: false });
        } catch (e: any) {
          set({ error: e.response?.data?.detail || "Login failed", isLoading: false });
          throw e;
        }
      },
      register: async (d) => {
        set({ isLoading: true, error: null });
        try {
          const { data } = await authApi.register(d);
          localStorage.setItem("access_token", data.access_token);
          localStorage.setItem("refresh_token", data.refresh_token);
          set({ user: data.user, isAuthenticated: true, isLoading: false });
        } catch (e: any) {
          set({ error: e.response?.data?.detail || "Registration failed", isLoading: false });
          throw e;
        }
      },
      logout: () => {
        localStorage.removeItem("access_token");
        localStorage.removeItem("refresh_token");
        set({ user: null, isAuthenticated: false, error: null });
      },
      clearError: () => set({ error: null }),
    }),
    { name: "auth", partialize: (s) => ({ user: s.user, isAuthenticated: s.isAuthenticated }) }
  )
);
