import axios, { AxiosError, InternalAxiosRequestConfig } from "axios";

const BASE = import.meta.env.VITE_API_URL || "/api";

export const apiClient = axios.create({ baseURL: BASE, timeout: 30_000 });

apiClient.interceptors.request.use((cfg: InternalAxiosRequestConfig) => {
  const token = localStorage.getItem("access_token");
  if (token) cfg.headers.Authorization = `Bearer ${token}`;
  return cfg;
});

apiClient.interceptors.response.use(
  (r) => r,
  async (err: AxiosError) => {
    const orig = err.config as InternalAxiosRequestConfig & { _retry?: boolean };
    if (err.response?.status === 401 && !orig._retry) {
      orig._retry = true;
      const rt = localStorage.getItem("refresh_token");
      if (rt) {
        try {
          const { data } = await axios.post(`${BASE}/auth/refresh`, { refresh_token: rt });
          localStorage.setItem("access_token", data.access_token);
          localStorage.setItem("refresh_token", data.refresh_token);
          orig.headers.Authorization = `Bearer ${data.access_token}`;
          return apiClient(orig);
        } catch {
          localStorage.clear();
          window.location.href = "/login";
        }
      }
    }
    return Promise.reject(err);
  }
);

export const authApi = {
  register: (d: { email: string; username: string; password: string; full_name?: string }) =>
    apiClient.post("/auth/register", d),
  login: (d: { email: string; password: string }) => apiClient.post("/auth/login", d),
};

export const documentsApi = {
  upload: (file: File, title?: string) => {
    const form = new FormData();
    form.append("file", file);
    if (title) form.append("title", title);
    return apiClient.post("/documents/upload", form);
  },
  list: (page = 1, pageSize = 20) =>
    apiClient.get("/documents", { params: { page, page_size: pageSize } }),
  get: (id: number) => apiClient.get(`/documents/${id}`),
  delete: (id: number) => apiClient.delete(`/documents/${id}`),
};

export async function* streamQuery(payload: {
  query: string; document_ids?: number[]; top_k?: number; hybrid_alpha?: number;
}): AsyncGenerator<{ type: string; [k: string]: unknown }> {
  const token = localStorage.getItem("access_token");
  const res = await fetch(`${BASE}/query/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`Query failed: ${res.statusText}`);
  const reader = res.body!.getReader();
  const dec = new TextDecoder();
  let buf = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    const lines = buf.split("\n");
    buf = lines.pop() ?? "";
    for (const line of lines) {
      if (line.startsWith("data: ")) {
        try { yield JSON.parse(line.slice(6)); } catch { /* skip */ }
      }
    }
  }
}
