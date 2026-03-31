/** Khớp schema backend (DocumentOut, IndexResult, QueryResponse, …). */

export interface DocumentRow {
  id: string;
  source_name: string;
  mime_type: string;
  version: number;
  department: string;
  tags: string[];
  content_hash: string | null;
  storage_path: string;
  created_at: string | null;
  updated_at: string | null;
  deleted: boolean;
}

export interface IndexResult {
  status: string;
  chunks: number;
  message: string;
}

export interface Conversation {
  id: string;
  title: string | null;
  department: string;
  created_at: string | null;
  updated_at: string | null;
}

export interface Source {
  doc_id?: string;
  chunk_index?: number | null;
  source_name?: string | null;
  distance?: number | null;
}

export interface ChatMessage {
  id: string;
  role: string;
  content: string;
  sources: Source[];
  retrieval_query: string | null;
  created_at: string | null;
}

export interface QueryResponse {
  answer: string;
  sources: Source[];
}

export interface HealthResponse {
  status: string;
  app_env: string;
}
