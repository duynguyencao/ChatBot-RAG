import type { ChangeEvent, RefObject } from "react";
import type { DocumentRow } from "../types";

interface DocumentsSectionProps {
  uploadDept: string;
  setUploadDept: (v: string) => void;
  uploadTags: string;
  setUploadTags: (v: string) => void;
  uploadBusy: boolean;
  docsLoading: boolean;
  onUpload: (files: FileList | null) => void;
  documents: DocumentRow[];
  includeDeleted: boolean;
  onIncludeDeletedChange: (v: boolean) => void;
  docBusyId: string | null;
  onReplaceVersion: (docId: string) => void;
  replaceFileInputRef: RefObject<HTMLInputElement>;
  onReplaceFileSelected: (e: ChangeEvent<HTMLInputElement>) => void;
  onDelete: (docId: string, label: string) => void;
  onReindex: (docId: string, force: boolean) => void | Promise<void>;
}

function fmtDate(iso: string | null): string {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

export function DocumentsSection({
  uploadDept,
  setUploadDept,
  uploadTags,
  setUploadTags,
  uploadBusy,
  docsLoading,
  onUpload,
  documents,
  includeDeleted,
  onIncludeDeletedChange,
  docBusyId,
  onReplaceVersion,
  replaceFileInputRef,
  onReplaceFileSelected,
  onDelete,
  onReindex,
}: DocumentsSectionProps) {
  return (
    <div className="doc-panel">
      <h2>Thêm tài liệu vào kho</h2>
      <div>
        <label htmlFor="dept">Phòng ban (metadata + lọc retrieve, tuỳ chọn)</label>
        <input
          id="dept"
          type="text"
          value={uploadDept}
          onChange={(e) => setUploadDept(e.target.value)}
          placeholder="vd: nhan-su"
        />
      </div>
      <div>
        <label htmlFor="tags">Tags (cách nhau dấu phẩy)</label>
        <input
          id="tags"
          type="text"
          value={uploadTags}
          onChange={(e) => setUploadTags(e.target.value)}
          placeholder="2026, quy-dinh"
        />
      </div>
      <div>
        <label htmlFor="file">File</label>
        <input
          id="file"
          type="file"
          accept=".pdf,.doc,.docx,.html,.htm,.txt,application/pdf"
          disabled={uploadBusy}
          onChange={(e) => void onUpload(e.target.files)}
        />
      </div>
      {uploadBusy && <span className="doc-muted">Đang index…</span>}

      <label className="doc-checkbox">
        <input
          type="checkbox"
          checked={includeDeleted}
          onChange={(e) => onIncludeDeletedChange(e.target.checked)}
        />
        Hiện cả tài liệu đã xóa mềm (soft-delete)
      </label>

      <div className="doc-list-mini">
        <input
          ref={replaceFileInputRef}
          type="file"
          className="doc-replace-input"
          accept=".pdf,.doc,.docx,.html,.htm,.txt,application/pdf"
          aria-hidden
          tabIndex={-1}
          onChange={(e) => void onReplaceFileSelected(e)}
        />
        <div className="section-label">
          Tài liệu ({documents.length})
          {docsLoading ? <span className="ux-spinner-inline" aria-hidden /> : null}
        </div>
        {docsLoading && documents.length === 0 ? (
          <p className="doc-muted doc-loading-hint" role="status">
            Đang tải danh sách…
          </p>
        ) : null}
        {!docsLoading && documents.length === 0 ? (
          <p className="doc-muted" style={{ margin: 0 }}>
            Chưa có — upload PDF/DOCX/HTML…
          </p>
        ) : null}
        {documents.length > 0 ? (
          <ul className="doc-rows">
            {documents.map((d) => (
              <li key={d.id} className={`doc-row ${d.deleted ? "doc-row-deleted" : ""}`}>
                <div className="doc-row-title">
                  <span className="doc-name" title={d.id}>
                    {d.source_name}
                    {d.deleted ? (
                      <span className="doc-badge-deleted"> đã xóa</span>
                    ) : null}
                  </span>
                  <span className="doc-meta">
                    v{d.version}
                    {d.department ? ` · ${d.department}` : ""}
                    {d.tags?.length ? ` · tags: ${d.tags.join(", ")}` : ""}
                  </span>
                </div>
                <details className="doc-details">
                  <summary>Metadata</summary>
                  <dl className="doc-dl">
                    <dt>doc_id</dt>
                    <dd className="doc-mono">{d.id}</dd>
                    <dt>mime</dt>
                    <dd>{d.mime_type}</dd>
                    <dt>content_hash</dt>
                    <dd className="doc-mono">{d.content_hash ?? "—"}</dd>
                    <dt>storage_path</dt>
                    <dd className="doc-mono">{d.storage_path}</dd>
                    <dt>created / updated</dt>
                    <dd>
                      {fmtDate(d.created_at)} → {fmtDate(d.updated_at)}
                    </dd>
                  </dl>
                </details>
                {!d.deleted ? (
                  <div className="doc-row-actions">
                    <button
                      type="button"
                      className="btn btn-sm"
                      disabled={docBusyId === d.id}
                      onClick={() => onReplaceVersion(d.id)}
                      title="Upload file mới — tăng phiên bản và index lại"
                    >
                      Cập nhật file
                    </button>
                    <button
                      type="button"
                      className="btn btn-sm"
                      disabled={docBusyId === d.id}
                      onClick={() => void onReindex(d.id, false)}
                      title="POST /reindex?force=false — bỏ qua nếu hash không đổi"
                    >
                      Index lại
                    </button>
                    <button
                      type="button"
                      className="btn btn-sm"
                      disabled={docBusyId === d.id}
                      onClick={() => void onReindex(d.id, true)}
                      title="POST /reindex?force=true — embed lại toàn bộ"
                    >
                      Index lại (ép)
                    </button>
                    <button
                      type="button"
                      className="btn btn-sm btn-danger"
                      disabled={docBusyId === d.id}
                      onClick={() => void onDelete(d.id, d.source_name)}
                      title="Soft-delete + xóa vector Chroma"
                    >
                      Xóa
                    </button>
                  </div>
                ) : (
                  <p className="doc-muted" style={{ margin: "0.25rem 0 0" }}>
                    Đã gỡ khỏi retrieve. Có thể xem trong danh sách khi bật &quot;Hiện cả tài liệu đã
                    xóa&quot;.
                  </p>
                )}
              </li>
            ))}
          </ul>
        ) : null}
      </div>
    </div>
  );
}
