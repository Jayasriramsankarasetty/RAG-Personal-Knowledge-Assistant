import { useState, useCallback } from "react";
import { useDropzone } from "react-dropzone";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { Upload, FileText, Trash2, CheckCircle, Clock, AlertCircle, Loader2, RefreshCw } from "lucide-react";
import { documentsApi } from "../../services/api";
import { formatDistanceToNow } from "date-fns";

const STATUS: Record<string, { icon: any; color: string; label: string; spin?: boolean }> = {
  pending:    { icon: Clock,       color: "text-yellow-500", label: "Pending" },
  processing: { icon: Loader2,     color: "text-blue-500",   label: "Processing", spin: true },
  completed:  { icon: CheckCircle, color: "text-green-500",  label: "Ready" },
  failed:     { icon: AlertCircle, color: "text-red-500",    label: "Failed" },
};

function fmtBytes(b: number) {
  if (b < 1024) return `${b} B`;
  if (b < 1024 ** 2) return `${(b / 1024).toFixed(1)} KB`;
  return `${(b / 1024 ** 2).toFixed(1)} MB`;
}

export default function DocumentsPage() {
  const qc = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState<string[]>([]);

  const { data, isLoading, refetch } = useQuery({
    queryKey: ["documents"],
    queryFn: async () => (await documentsApi.list()).data,
    refetchInterval: (d: any) =>
      d?.documents?.some((x: any) => ["pending", "processing"].includes(x.status)) ? 3000 : false,
  });

  const del = useMutation({
    mutationFn: (id: number) => documentsApi.delete(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["documents"] }),
  });

  const onDrop = useCallback(async (files: File[]) => {
    setError(null);
    for (const f of files) {
      setUploading((p) => [...p, f.name]);
      try {
        await documentsApi.upload(f);
        qc.invalidateQueries({ queryKey: ["documents"] });
      } catch (e: any) {
        setError(e.response?.data?.detail || `Failed to upload ${f.name}`);
      } finally {
        setUploading((p) => p.filter((n) => n !== f.name));
      }
    }
  }, [qc]);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      "application/pdf": [".pdf"],
      "text/plain": [".txt"],
      "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [".docx"],
      "text/markdown": [".md"],
    },
    maxSize: 50 * 1024 * 1024,
  });

  return (
    <div className="max-w-4xl mx-auto py-8 px-4 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Documents</h1>
          <p className="text-sm text-gray-500 mt-0.5">Upload files to build your knowledge base.</p>
        </div>
        <button onClick={() => refetch()} className="flex items-center gap-1.5 text-sm text-gray-400 hover:text-gray-700">
          <RefreshCw size={13} /> Refresh
        </button>
      </div>

      {/* Dropzone */}
      <div {...getRootProps()}
        className={`border-2 border-dashed rounded-2xl p-10 text-center cursor-pointer transition-all
          ${isDragActive ? "border-indigo-500 bg-indigo-50" : "border-gray-300 bg-gray-50 hover:border-indigo-400 hover:bg-indigo-50/40"}`}>
        <input {...getInputProps()} />
        <Upload size={32} className={`mx-auto mb-3 ${isDragActive ? "text-indigo-500" : "text-gray-400"}`} />
        {isDragActive
          ? <p className="font-medium text-indigo-600">Drop files here…</p>
          : <>
              <p className="font-medium text-gray-700">Drag & drop or click to browse</p>
              <p className="text-sm text-gray-400 mt-1">PDF, TXT, DOCX, MD — up to 50 MB each</p>
            </>}
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 rounded-lg px-4 py-3 text-sm flex items-center gap-2">
          <AlertCircle size={15} /> {error}
        </div>
      )}

      {uploading.map((n) => (
        <div key={n} className="flex items-center gap-2 text-sm text-blue-700 bg-blue-50 rounded-lg px-3 py-2">
          <Loader2 size={13} className="animate-spin" /> Uploading {n}…
        </div>
      ))}

      {/* List */}
      {isLoading ? (
        <div className="text-center py-16 text-gray-400">
          <Loader2 size={28} className="animate-spin mx-auto mb-2" /> Loading…
        </div>
      ) : data?.documents?.length === 0 ? (
        <div className="text-center py-20 text-gray-400">
          <FileText size={44} className="mx-auto mb-3 opacity-30" />
          <p className="font-medium text-gray-600">No documents yet</p>
          <p className="text-sm mt-1">Upload your first document above.</p>
        </div>
      ) : (
        <div className="space-y-2">
          {data?.documents?.map((doc: any) => {
            const s = STATUS[doc.status] || STATUS.pending;
            const Icon = s.icon;
            return (
              <div key={doc.id}
                className="flex items-center gap-3 bg-white border border-gray-200 rounded-xl px-4 py-3 shadow-sm hover:shadow-md transition-shadow">
                <FileText size={18} className="text-indigo-400 shrink-0" />
                <div className="flex-1 min-w-0">
                  <p className="font-medium text-gray-900 truncate text-sm">{doc.title}</p>
                  <p className="text-xs text-gray-400 truncate mt-0.5">
                    {doc.original_filename} · {fmtBytes(doc.file_size)}
                    {doc.chunk_count > 0 && ` · ${doc.chunk_count} chunks`}
                    {" · "}{formatDistanceToNow(new Date(doc.created_at), { addSuffix: true })}
                  </p>
                  {doc.error_message && (
                    <p className="text-xs text-red-500 truncate mt-0.5" title={doc.error_message}>
                      {doc.error_message}
                    </p>
                  )}
                </div>
                <span className={`flex items-center gap-1 text-xs font-medium ${s.color}`}>
                  <Icon size={13} className={s.spin ? "animate-spin" : ""} /> {s.label}
                </span>
                <button
                  onClick={() => { if (confirm(`Delete "${doc.title}"?`)) del.mutate(doc.id); }}
                  className="text-gray-300 hover:text-red-500 transition-colors p-1 rounded">
                  <Trash2 size={15} />
                </button>
              </div>
            );
          })}
          <p className="text-xs text-center text-gray-400 pt-1">{data?.total} document{data?.total !== 1 ? "s" : ""} total</p>
        </div>
      )}
    </div>
  );
}
