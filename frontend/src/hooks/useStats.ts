import { useQuery } from "@tanstack/react-query";
import { apiClient } from "../services/api";

interface Stats {
  user_id: number;
  documents: {
    total: number;
    completed: number;
    processing: number;
    pending: number;
    failed: number;
  };
  chunks_indexed: number;
}

export function useStats() {
  return useQuery<Stats>({
    queryKey: ["stats"],
    queryFn: async () => (await apiClient.get("/stats")).data,
    staleTime: 15_000,
    refetchInterval: 30_000,
  });
}
