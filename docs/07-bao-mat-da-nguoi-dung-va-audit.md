# Bảo mật đa người dùng & audit

Tài liệu mô tả **lộ trình** sản phẩm thị trường và phần **đã có code** trong repo.

---

## 1. Phân tách secret (đã nhắc ở mục 6)

- **Gemini / embedding**: chỉ server; không expose lên client.
- **`RAG_API_KEYS`**: khóa REST tùy chọn (BFF, partner). Không thay thế **OAuth2/OIDC** đăng nhập người dùng cuối.

---

## 2. Đăng nhập & phân quyền theo tài liệu / team (lộ trình)

| Mức | Cách làm phổ biến |
|-----|-------------------|
| MVP nội bộ | Một API key chung + VPN |
| Sản phẩm | **OAuth2 / OIDC** (Azure AD, Google Workspace, Keycloak) — JWT có `sub`, `groups` / `roles` |
| Tài liệu | Gắn `department` / `team_id` / ACL trong metadata khi index; filter retrieve + **kiểm tra** lại trước khi trả chunk |

Trong repo hiện tại: filter **`department`** trên metadata Chroma (và soft-delete) — đủ demo; **RBAC đầy đủ** cần thêm bảng quyền + gắn user → team → doc.

---

## 3. Audit (ai hỏi gì, truy xuất nguồn nào)

### Bật `AUDIT_ENABLED=true`

- Ghi bảng **`audit_events`** (SQLite) với các sự kiện tối thiểu:
  - `rag_query` — sau `POST /api/v1/query` (tóm tắt câu hỏi, danh sách `doc_id` trong sources)
  - `chat_message` — sau gửi tin chat (conversation_id, số nguồn)

**Không** lưu toàn bộ câu trả lời LLM theo mặc định (giảm PII); có thể mở rộng `meta_json` theo compliance.

### Truy vấn thủ công (SQLite)

```sql
SELECT created_at, kind, actor_hint, summary, path
FROM audit_events
ORDER BY created_at DESC
LIMIT 100;
```

### Bảng chat đã có sẵn

- `chat_messages.retrieval_query` — câu truy vấn embedding (rewrite/multi-query).
- `chat_messages.sources_json` — nguồn đã trích — phục vụ **audit nội dung** chi tiết hơn.

---

## 4. Compliance (GDPR, nội bộ)

- Thời gian **lưu log** / **xoá theo chính sách** (retention job).
- **Ẩn danh hoá** actor trong log nếu cần.
- **Export** dữ liệu cho chủ thể — thiết kế schema từ đầu.

---

## 5. File liên quan

| File | Vai trò |
|------|---------|
| `rag_product/models_audit.py` | ORM `AuditEvent` |
| `rag_product/audit_service.py` | `log_audit_event`, mask API key |
| `rag_product/middleware_http.py` | `X-API-Key` tùy chọn |
| `rag_product/chat_routes.py` | Ghi audit sau chat |
