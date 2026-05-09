import { useCallback, useEffect, useRef, useState } from "react";
import {
  apiFetch,
  getApiBase,
  getStoredApiKey,
  parseJson,
  setStoredApiKey,
} from "./api";
import { DocumentsSection } from "./components/DocumentsSection";
import "./App.css";
import type {
  ChatMessage,
  Conversation,
  DocumentRow,
  HealthResponse,
  IndexResult,
  QueryResponse,
} from "./types";

export default function App() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [apiKeyInput, setApiKeyInput] = useState(() => getStoredApiKey() ?? "");
  const [useRewrite, setUseRewrite] = useState(true);
  const [useMultiQuery, setUseMultiQuery] = useState(false);
  const [topK, setTopK] = useState(5);

  const [mainTab, setMainTab] = useState<"chat" | "query">("chat");
  const [queryText, setQueryText] = useState("");
  const [queryTopK, setQueryTopK] = useState(5);
  const [queryDept, setQueryDept] = useState("");
  const [queryLoading, setQueryLoading] = useState(false);
  const [queryResult, setQueryResult] = useState<QueryResponse | null>(null);

  const [documents, setDocuments] = useState<DocumentRow[]>([]);
  const [includeDeleted, setIncludeDeleted] = useState(false);
  const [uploadDept, setUploadDept] = useState("");
  const [uploadTags, setUploadTags] = useState("");
  const [uploadBusy, setUploadBusy] = useState(false);
  const [docBusyId, setDocBusyId] = useState<string | null>(null);
  const [convBusyId, setConvBusyId] = useState<string | null>(null);
  const replaceFileInputRef = useRef<HTMLInputElement>(null);
  const replaceDocIdRef = useRef<string | null>(null);

  const [newConvDept, setNewConvDept] = useState("");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthErr, setHealthErr] = useState(false);

  const [conversationsLoading, setConversationsLoading] = useState(true);
  const [messagesLoading, setMessagesLoading] = useState(false);
  const [docsLoading, setDocsLoading] = useState(false);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const composerInputRef = useRef<HTMLTextAreaElement>(null);

  const loadConversations = useCallback(async () => {
    setErr(null);
    setConversationsLoading(true);
    try {
      const r = await apiFetch("/api/v1/conversations?limit=50");
      const data = await parseJson<Conversation[]>(r);
      setConversations(data);
    } catch (e: unknown) {
      setErr(e instanceof Error ? e.message : String(e));
      setConversations([]);
    } finally {
      setConversationsLoading(false);
    }
  }, []);

  const loadDocuments = useCallback(async () => {
    setDocsLoading(true);
    try {
      const r = await apiFetch(`/api/v1/documents?include_deleted=${includeDeleted}`);
      const data = await parseJson<DocumentRow[]>(r);
      setDocuments(data);
    } catch (e: unknown) {
      setDocuments([]);
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setDocsLoading(false);
    }
  }, [includeDeleted]);

  const loadMessages = useCallback(async (cid: string) => {
    setErr(null);
    setMessagesLoading(true);
    try {
      const r = await apiFetch(`/api/v1/conversations/${cid}/messages`);
      const data = await parseJson<ChatMessage[]>(r);
      setMessages(data);
    } catch (e: unknown) {
      setErr(e instanceof Error ? e.message : String(e));
      setMessages([]);
    } finally {
      setMessagesLoading(false);
    }
  }, []);

  useEffect(() => {
    loadConversations().catch(() => undefined);
  }, [loadConversations]);

  useEffect(() => {
    loadDocuments().catch(() => undefined);
  }, [loadDocuments]);

  useEffect(() => {
    let cancelled = false;
    apiFetch("/health")
      .then(async (r) => {
        if (!r.ok) throw new Error(String(r.status));
        return r.json() as Promise<HealthResponse>;
      })
      .then((h) => {
        if (!cancelled) {
          setHealth(h);
          setHealthErr(false);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setHealth(null);
          setHealthErr(true);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!activeId) {
      setMessages([]);
      return;
    }
    loadMessages(activeId).catch(() => undefined);
  }, [activeId, loadMessages]);

  useEffect(() => {
    if (mainTab !== "chat") return;
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, mainTab]);

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") setErr(null);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  function flashInfo(msg: string) {
    setInfo(msg);
    window.setTimeout(() => setInfo(null), 4500);
  }

  async function handleUpload(fileList: FileList | null) {
    const file = fileList?.[0];
    if (!file) return;
    setErr(null);
    setUploadBusy(true);
    try {
      const tags = uploadTags
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const form = new FormData();
      form.append("file", file);
      form.append("department", uploadDept.trim());
      form.append("tags_json", JSON.stringify(tags));
      const r = await apiFetch("/api/v1/documents", { method: "POST", body: form });
      await parseJson<unknown>(r);
      await loadDocuments();
      flashInfo("Đã upload và index tài liệu mới.");
    } catch (e: unknown) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setUploadBusy(false);
    }
  }

  function startReplaceVersion(docId: string) {
    replaceDocIdRef.current = docId;
    replaceFileInputRef.current?.click();
  }

  async function handleReplaceFileSelected(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    const docId = replaceDocIdRef.current;
    replaceDocIdRef.current = null;
    e.target.value = "";
    if (!file || !docId) return;
    setErr(null);
    setDocBusyId(docId);
    try {
      const form = new FormData();
      form.append("file", file);
      const r = await apiFetch(`/api/v1/documents/${docId}/versions`, {
        method: "POST",
        body: form,
      });
      await parseJson<unknown>(r);
      await loadDocuments();
      flashInfo("Đã cập nhật phiên bản và index lại.");
    } catch (err: unknown) {
      setErr(err instanceof Error ? err.message : String(err));
    } finally {
      setDocBusyId(null);
    }
  }

  async function handleDeleteDocument(docId: string, label: string) {
    if (
      !window.confirm(
        `Xóa tài liệu khỏi kho RAG?\n\n"${label}"\n\nVector sẽ bị gỡ; bản ghi soft-delete trên server.`,
      )
    ) {
      return;
    }
    setErr(null);
    setDocBusyId(docId);
    try {
      const r = await apiFetch(`/api/v1/documents/${docId}`, { method: "DELETE" });
      await parseJson<unknown>(r);
      await loadDocuments();
      flashInfo("Đã xóa tài liệu (soft-delete + gỡ vector).");
    } catch (err: unknown) {
      setErr(err instanceof Error ? err.message : String(err));
    } finally {
      setDocBusyId(null);
    }
  }

  async function handleReindex(docId: string, force: boolean) {
    setErr(null);
    setDocBusyId(docId);
    try {
      const r = await apiFetch(
        `/api/v1/documents/${docId}/reindex?force=${force ? "true" : "false"}`,
        { method: "POST" },
      );
      const data = await parseJson<IndexResult>(r);
      await loadDocuments();
      flashInfo(
        `Reindex: ${data.status} — ${data.chunks} chunk(s). ${data.message || ""}`.trim(),
      );
    } catch (err: unknown) {
      setErr(err instanceof Error ? err.message : String(err));
    } finally {
      setDocBusyId(null);
    }
  }

  async function handleDeleteConversation(c: Conversation) {
    const label = c.title || `${c.id.slice(0, 8)}…`;
    if (
      !window.confirm(
        `Xóa phiên hội thoại và toàn bộ tin?\n\n"${label}"\n\nHành động không hoàn tác.`,
      )
    ) {
      return;
    }
    setErr(null);
    setConvBusyId(c.id);
    try {
      const r = await apiFetch(`/api/v1/conversations/${c.id}`, { method: "DELETE" });
      await parseJson<unknown>(r);
      if (activeId === c.id) {
        setActiveId(null);
        setMessages([]);
      }
      await loadConversations();
      flashInfo(`Đã xóa phiên "${label}".`);
    } catch (e: unknown) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setConvBusyId(null);
    }
  }

  async function handleNewChat() {
    setErr(null);
    setLoading(true);
    try {
      const r = await apiFetch("/api/v1/conversations", {
        method: "POST",
        body: JSON.stringify({ title: null, department: newConvDept.trim() }),
      });
      const row = await parseJson<Conversation>(r);
      setConversations((prev) => [row, ...prev]);
      setActiveId(row.id);
      setMessages([]);
      setMainTab("chat");
      flashInfo("Đã tạo phiên — phòng ban lọc retrieve: " + (row.department || "(không)"));
    } catch (e: unknown) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }

  async function handleSend() {
    const text = input.trim();
    if (!text || !activeId) return;
    setErr(null);
    setLoading(true);
    try {
      const r = await apiFetch(`/api/v1/conversations/${activeId}/messages`, {
        method: "POST",
        body: JSON.stringify({
          content: text,
          top_k: Math.min(50, Math.max(1, topK)),
          use_rewrite: useRewrite,
          use_multi_query: useMultiQuery,
        }),
      });
      await parseJson<unknown>(r);
      await loadMessages(activeId);
      await loadConversations();
      setInput("");
      setTimeout(() => composerInputRef.current?.focus(), 0);
    } catch (e: unknown) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }

  async function handleQuerySubmit() {
    const q = queryText.trim();
    if (!q) return;
    setErr(null);
    setQueryLoading(true);
    setQueryResult(null);
    try {
      const dept = queryDept.trim();
      const r = await apiFetch("/api/v1/query", {
        method: "POST",
        body: JSON.stringify({
          question: q,
          top_k: Math.min(50, Math.max(1, queryTopK)),
          department: dept === "" ? null : dept,
        }),
      });
      const data = await parseJson<QueryResponse>(r);
      setQueryResult(data);
    } catch (e: unknown) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setQueryLoading(false);
    }
  }

  function saveApiKey() {
    setStoredApiKey(apiKeyInput.trim() || null);
    setErr(null);
  }

  const apiMode =
    getApiBase() === "" ? "proxy → FastAPI (dev)" : `trực tiếp: ${getApiBase()}`;

  const activeConv = conversations.find((c) => c.id === activeId);

  const swaggerHint =
    getApiBase() === ""
      ? `${typeof window !== "undefined" ? window.location.origin : ""} — mở API docs tại backend (vd. http://127.0.0.1:8080/docs)`
      : `${getApiBase().replace(/\/$/, "")}/docs`;

  return (
    <div className="app">
      <aside className="sidebar">
        <h1>RAG Chat</h1>
        <div className="rag-info">
          <strong>Trả lời lấy từ đâu?</strong> Bot chỉ dùng nội dung đã <strong>upload</strong> và server
          đã <strong>index</strong> (chunk → embedding → Chroma + SQLite).{" "}
          <strong>Chat</strong> dùng{" "}
          <code className="rag-code">/api/v1/conversations/.../messages</code>;{" "}
          <strong>Hỏi nhanh</strong> dùng <code className="rag-code">POST /api/v1/query</code> (không lưu
          phiên).
        </div>

        <DocumentsSection
          uploadDept={uploadDept}
          setUploadDept={setUploadDept}
          uploadTags={uploadTags}
          setUploadTags={setUploadTags}
          uploadBusy={uploadBusy}
          docsLoading={docsLoading}
          onUpload={handleUpload}
          documents={documents}
          includeDeleted={includeDeleted}
          onIncludeDeletedChange={setIncludeDeleted}
          docBusyId={docBusyId}
          onReplaceVersion={startReplaceVersion}
          replaceFileInputRef={replaceFileInputRef}
          onReplaceFileSelected={handleReplaceFileSelected}
          onDelete={handleDeleteDocument}
          onReindex={handleReindex}
        />

        <div className="section-label">Hội thoại</div>
        <div className="new-conv-row">
          <label htmlFor="conv-dept">Phòng ban phiên (lọc retrieve, giống query)</label>
          <input
            id="conv-dept"
            type="text"
            value={newConvDept}
            onChange={(e) => setNewConvDept(e.target.value)}
            placeholder="Áp dụng khi tạo phiên mới — vd: nhan-su"
          />
        </div>
        <button type="button" className="btn btn-primary" onClick={handleNewChat} disabled={loading}>
          + Phiên mới
        </button>
        <div className="conv-list">
          {conversationsLoading && (
            <p className="conv-loading" role="status">
              Đang tải phiên…
            </p>
          )}
          {!conversationsLoading && conversations.length === 0 && (
            <p className="conv-empty">Chưa có phiên — bấm &quot;Phiên mới&quot;.</p>
          )}
          {conversations.map((c) => (
            <div key={c.id} className="conv-item-row">
              <button
                type="button"
                className={`conv-item ${activeId === c.id ? "active" : ""}`}
                onClick={() => {
                  setActiveId(c.id);
                  setMainTab("chat");
                }}
              >
                <span className="conv-item-title">{c.title || c.id.slice(0, 8) + "…"}</span>
                {c.department ? (
                  <span className="conv-item-sub">Phòng ban: {c.department}</span>
                ) : (
                  <span className="conv-item-sub muted">Không lọc phòng ban</span>
                )}
              </button>
              <button
                type="button"
                className="conv-delete"
                aria-label={`Xóa phiên ${c.title || c.id.slice(0, 8)}`}
                disabled={convBusyId === c.id || loading}
                title="Xóa phiên"
                onClick={(e) => {
                  e.stopPropagation();
                  void handleDeleteConversation(c);
                }}
              >
                ×
              </button>
            </div>
          ))}
        </div>
        <div className="settings">
          <div className="health-row">
            <span
              className={`health-dot ${healthErr ? "bad" : health?.status === "ok" ? "ok" : "unknown"}`}
              title={healthErr ? "Không gọi được /health" : "/health"}
            />
            <span>
              {healthErr
                ? "Backend: không kết nối (/health)"
                : health
                  ? `Backend: ${health.status} (${health.app_env})`
                  : "Đang kiểm tra…"}
            </span>
          </div>
          <div>API: {apiMode}</div>
          <div className="settings-hint">
            OpenAPI/Swagger: <span className="doc-mono settings-mono">{swaggerHint}</span>
          </div>
          <label>
            X-API-Key (nếu server bật RAG_API_KEYS)
            <input
              type="password"
              autoComplete="off"
              value={apiKeyInput}
              onChange={(e) => setApiKeyInput(e.target.value)}
              onBlur={saveApiKey}
              placeholder="để trống nếu không dùng"
            />
          </label>
        </div>
      </aside>
      <main className="main">
        <div className="main-tabs" role="tablist" aria-label="Chế độ trả lời">
          <button
            type="button"
            role="tab"
            aria-selected={mainTab === "chat"}
            id="tab-chat"
            className={`main-tab ${mainTab === "chat" ? "active" : ""}`}
            onClick={() => setMainTab("chat")}
          >
            Chat (phiên đã lưu)
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mainTab === "query"}
            id="tab-query"
            className={`main-tab ${mainTab === "query" ? "active" : ""}`}
            onClick={() => setMainTab("query")}
          >
            Hỏi nhanh (POST /api/v1/query)
          </button>
        </div>

        {info && (
          <div className="info-banner" role="status">
            <span className="banner-text">{info}</span>
            <button type="button" className="banner-dismiss" aria-label="Đóng thông báo" onClick={() => setInfo(null)}>
              ×
            </button>
          </div>
        )}
        {err && (
          <div className="error-banner" role="alert" aria-live="assertive">
            <p className="error-text">{err}</p>
            <button type="button" className="banner-dismiss" aria-label="Đóng lỗi" onClick={() => setErr(null)}>
              ×
            </button>
          </div>
        )}

        {mainTab === "query" && (
          <div className="query-workspace" role="tabpanel" aria-labelledby="tab-query" id="panel-query">
            <p className="query-intro">
              Một câu hỏi — không ghi vào phiên hội thoại. Tham số giống{" "}
              <code className="rag-code">QueryRequest</code> (question, top_k, department).
            </p>
            <div className="query-fields">
              <label>
                Phòng ban (tuỳ chọn, lọc metadata)
                <input
                  type="text"
                  value={queryDept}
                  onChange={(e) => setQueryDept(e.target.value)}
                  placeholder="Để trống = không lọc"
                />
              </label>
              <label>
                top_k (1–50)
                <input
                  type="number"
                  min={1}
                  max={50}
                  value={queryTopK}
                  onChange={(e) => setQueryTopK(Number(e.target.value) || 5)}
                />
              </label>
            </div>
            <textarea
              className="query-textarea"
              value={queryText}
              onChange={(e) => setQueryText(e.target.value)}
              placeholder="Câu hỏi…"
              rows={4}
              disabled={queryLoading}
            />
            <div className="query-actions">
              <button
                type="button"
                className="btn btn-primary"
                disabled={queryLoading || !queryText.trim()}
                onClick={() => void handleQuerySubmit()}
              >
                {queryLoading ? (
                  <>
                    <span className="ux-spinner-btn" aria-hidden />
                    Đang truy vấn…
                  </>
                ) : (
                  "Gửi (query)"
                )}
              </button>
            </div>
            {queryResult && (
              <div className="query-result">
                <h3 className="query-result-title">Trả lời</h3>
                <div className="bubble assistant query-answer">{queryResult.answer}</div>
                {queryResult.sources?.length > 0 && (
                  <details className="sources" open>
                    <summary>Nguồn</summary>
                    <ul>
                      {queryResult.sources.map((s, i) => (
                        <li key={i}>
                          {String(s.source_name ?? s.doc_id ?? "?")} — chunk{" "}
                          {String(s.chunk_index ?? "?")} — distance{" "}
                          {s.distance != null ? Number(s.distance).toFixed(4) : "?"}
                        </li>
                      ))}
                    </ul>
                  </details>
                )}
              </div>
            )}
          </div>
        )}

        {mainTab === "chat" && (
          <div className="chat-workspace" role="tabpanel" aria-labelledby="tab-chat" id="panel-chat">
            {activeId && activeConv && (
              <div className="main-hint">
                Phiên đang chọn — lọc retrieve theo phòng ban:{" "}
                <strong>{activeConv.department || "(không — mọi tài liệu)"}</strong>. Mỗi câu trả lời có{" "}
                <strong>Nguồn</strong> (chunk đã trích).
              </div>
            )}
            {!activeId && (
              <div className="empty">
                Chọn một phiên hoặc tạo <strong>Phiên mới</strong>. Có thể dùng tab{" "}
                <strong>Hỏi nhanh</strong> để gọi <code className="rag-code">/api/v1/query</code> không
                cần phiên.
              </div>
            )}
            {activeId && (
              <>
                <div className="messages" aria-busy={messagesLoading || loading}>
                  {messagesLoading && messages.length === 0 && (
                    <div className="messages-loading" role="status">
                      <span className="ux-spinner" />
                      Đang tải lịch sử…
                    </div>
                  )}
                  {!messagesLoading && messages.length === 0 && (
                    <div className="messages-empty" role="status">
                      <p>Chưa có tin trong phiên này. Gõ câu hỏi bên dưới — bot trả lời từ tài liệu đã upload.</p>
                    </div>
                  )}
                  {messages.map((m) => (
                    <div key={m.id} className={`bubble ${m.role}`}>
                      {m.content}
                      {m.role === "assistant" && m.retrieval_query && (
                        <details className="sources retrieval-debug">
                          <summary>Truy vấn retrieve (debug)</summary>
                          <pre className="retrieval-pre">{m.retrieval_query}</pre>
                        </details>
                      )}
                      {m.role === "assistant" && m.sources?.length > 0 && (
                        <details className="sources">
                          <summary>Nguồn (đoạn đã trích trong tài liệu)</summary>
                          <ul>
                            {m.sources.map((s, i) => (
                              <li key={i}>
                                {String(s.source_name ?? s.doc_id ?? "?")} — chunk{" "}
                                {String(s.chunk_index ?? "?")} — distance{" "}
                                {s.distance != null ? Number(s.distance).toFixed(4) : "?"}
                              </li>
                            ))}
                          </ul>
                        </details>
                      )}
                    </div>
                  ))}
                  <div ref={messagesEndRef} />
                </div>
                <div className="composer">
                  <div className="toolbar">
                    <label className="toolbar-topk">
                      top_k
                      <input
                        type="number"
                        min={1}
                        max={50}
                        value={topK}
                        onChange={(e) => setTopK(Number(e.target.value) || 5)}
                      />
                    </label>
                    <label>
                      <input
                        type="checkbox"
                        checked={useRewrite}
                        onChange={(e) => setUseRewrite(e.target.checked)}
                      />
                      Rewrite
                    </label>
                    <label>
                      <input
                        type="checkbox"
                        checked={useMultiQuery}
                        onChange={(e) => setUseMultiQuery(e.target.checked)}
                      />
                      Multi-query
                    </label>
                  </div>
                  <div className="composer-row">
                    <textarea
                      ref={composerInputRef}
                      value={input}
                      onChange={(e) => setInput(e.target.value)}
                      placeholder="Nhập câu hỏi về nội dung trong tài liệu đã upload…"
                      onKeyDown={(e) => {
                        if (e.key === "Enter" && !e.shiftKey) {
                          e.preventDefault();
                          void handleSend();
                        }
                      }}
                      disabled={loading}
                      aria-label="Nội dung câu hỏi"
                    />
                    <button
                      type="button"
                      className="btn btn-primary btn-send"
                      onClick={() => void handleSend()}
                      disabled={loading || !input.trim()}
                    >
                      {loading ? (
                        <>
                          <span className="ux-spinner-btn" aria-hidden />
                          Đang gửi…
                        </>
                      ) : (
                        "Gửi"
                      )}
                    </button>
                  </div>
                </div>
              </>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
