import { useState, useRef, useEffect } from "react";
import { Send, Loader2, FileText, Zap, ChevronDown, ChevronUp } from "lucide-react";
import ReactMarkdown from "react-markdown";
import { streamQuery } from "../../services/api";

interface Source {
  document_id: number; document_title: string; chunk_index: number;
  content: string; relevance_score: number;
}
interface Message {
  id: string; role: "user" | "assistant"; content: string;
  sources?: Source[]; isStreaming?: boolean; timestamp: Date;
}

export default function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [alpha, setAlpha] = useState(0.5);
  const [topK, setTopK] = useState(5);
  const [openSources, setOpenSources] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages]);

  const send = async () => {
    const query = input.trim();
    if (!query || isLoading) return;

    const uid = crypto.randomUUID();
    const aid = crypto.randomUUID();
    setMessages((p) => [...p,
      { id: uid, role: "user", content: query, timestamp: new Date() },
      { id: aid, role: "assistant", content: "", sources: [], isStreaming: true, timestamp: new Date() },
    ]);
    setInput("");
    setIsLoading(true);

    try {
      for await (const ev of streamQuery({ query, top_k: topK, hybrid_alpha: alpha })) {
        if (ev.type === "sources") {
          setMessages((p) => p.map((m) => m.id === aid ? { ...m, sources: ev.sources as Source[] } : m));
        } else if (ev.type === "token") {
          setMessages((p) => p.map((m) => m.id === aid ? { ...m, content: m.content + (ev.content as string) } : m));
        } else if (ev.type === "done") {
          setMessages((p) => p.map((m) => m.id === aid ? { ...m, isStreaming: false } : m));
        } else if (ev.type === "error") {
          setMessages((p) => p.map((m) => m.id === aid ? { ...m, content: `❌ ${ev.message}`, isStreaming: false } : m));
        }
      }
    } catch (e: any) {
      setMessages((p) => p.map((m) => m.id === aid ? { ...m, content: `❌ ${e.message}`, isStreaming: false } : m));
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-full">
      {/* Settings bar */}
      <div className="flex items-center gap-6 px-4 py-2 bg-white border-b border-gray-200 text-sm">
        <div className="flex items-center gap-2">
          <Zap size={13} className="text-indigo-500" />
          <span className="text-gray-400 text-xs">BM25 ←→ Semantic</span>
          <input type="range" min={0} max={1} step={0.1} value={alpha}
            onChange={(e) => setAlpha(Number(e.target.value))}
            className="w-20 accent-indigo-600" />
          <span className="text-xs text-gray-600 w-6">{alpha.toFixed(1)}</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="text-gray-400 text-xs">Top-K:</span>
          <select value={topK} onChange={(e) => setTopK(Number(e.target.value))}
            className="text-xs border border-gray-200 rounded px-1.5 py-0.5 text-gray-700">
            {[3, 5, 8, 10, 15, 20].map((k) => <option key={k}>{k}</option>)}
          </select>
        </div>
        {messages.length > 0 && (
          <button onClick={() => setMessages([])} className="ml-auto text-xs text-gray-400 hover:text-gray-600">
            Clear chat
          </button>
        )}
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-4 py-6 space-y-5">
        {messages.length === 0 && (
          <div className="text-center mt-24 text-gray-400">
            <div className="text-5xl mb-4">🧠</div>
            <p className="text-lg font-semibold text-gray-600">Ask your knowledge base anything</p>
            <p className="text-sm mt-1">Upload documents first via the Documents tab.</p>
          </div>
        )}

        {messages.map((msg) => (
          <div key={msg.id} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
            <div className={`max-w-2xl w-full ${msg.role === "user" ? "ml-16" : "mr-4"}`}>
              {msg.role === "user" ? (
                <div className="bg-indigo-600 text-white rounded-2xl rounded-tr-sm px-4 py-3 text-sm">
                  {msg.content}
                </div>
              ) : (
                <div className="space-y-2">
                  <div className="bg-white border border-gray-200 rounded-2xl rounded-tl-sm px-4 py-3 shadow-sm text-sm">
                    {msg.content ? (
                      <div className="prose prose-sm max-w-none text-gray-800">
                        <ReactMarkdown>{msg.content}</ReactMarkdown>
                      </div>
                    ) : (
                      <span className="text-gray-400 text-xs">Thinking…</span>
                    )}
                    {msg.isStreaming && (
                      <span className="inline-block w-1.5 h-4 bg-indigo-500 ml-0.5 cursor-blink rounded-sm align-middle" />
                    )}
                  </div>

                  {msg.sources && msg.sources.length > 0 && (
                    <div>
                      <button
                        onClick={() => setOpenSources(openSources === msg.id ? null : msg.id)}
                        className="flex items-center gap-1 text-xs text-gray-400 hover:text-indigo-600 transition-colors"
                      >
                        <FileText size={11} />
                        {msg.sources.length} source{msg.sources.length > 1 ? "s" : ""}
                        {openSources === msg.id ? <ChevronUp size={11} /> : <ChevronDown size={11} />}
                      </button>

                      {openSources === msg.id && (
                        <div className="mt-2 space-y-1.5">
                          {msg.sources.map((src, i) => (
                            <div key={i} className="bg-gray-50 border border-gray-200 rounded-lg p-3 text-xs">
                              <div className="flex justify-between mb-1">
                                <span className="font-medium text-gray-700 truncate">{src.document_title}</span>
                                <span className="text-indigo-600 ml-2 shrink-0">
                                  {Math.round(src.relevance_score * 1000) / 10}% match
                                </span>
                              </div>
                              <p className="text-gray-500 line-clamp-2">{src.content}</p>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}
              <p className="text-xs text-gray-300 mt-1 px-1">{msg.timestamp.toLocaleTimeString()}</p>
            </div>
          </div>
        ))}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="border-t border-gray-200 bg-white px-4 py-3">
        <div className="flex items-end gap-2 max-w-3xl mx-auto">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }}
            placeholder="Ask a question about your documents… (Enter to send)"
            rows={1}
            className="flex-1 resize-none border border-gray-300 rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 max-h-32 overflow-y-auto"
            style={{ minHeight: "44px" }}
          />
          <button onClick={send} disabled={!input.trim() || isLoading}
            className="shrink-0 bg-indigo-600 hover:bg-indigo-700 disabled:bg-gray-200 text-white rounded-xl p-2.5 transition-colors">
            {isLoading ? <Loader2 size={20} className="animate-spin" /> : <Send size={20} />}
          </button>
        </div>
      </div>
    </div>
  );
}
