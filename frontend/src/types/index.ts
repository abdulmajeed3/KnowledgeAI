export type DocumentStatus = 'pending' | 'processing' | 'completed' | 'failed';

export interface Document {
  id: string;
  original_filename: string;
  content_type: string;
  file_size: number;
  status: DocumentStatus;
  error_message: string | null;
  page_count: number | null;
  word_count: number | null;
  processed_at: string | null;
  chunk_count: number;
  created_at: string;
  updated_at: string;
}

export interface DocumentChunk {
  id: string;
  document_id: string;
  chunk_index: number;
  content: string;
  page_number: number | null;
  char_start: number | null;
  char_end: number | null;
  created_at: string;
}

export interface DocumentListResponse {
  items: Document[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface Conversation {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ConversationListResponse {
  items: Conversation[];
  total: number;
}

export interface SourceCitation {
  document_id: string;
  document_name: string;
  excerpt: string;
  page_number: number | null;
  chunk_index: number;
  relevance_score: number;
}

export interface Message {
  id: string;
  conversation_id: string;
  role: 'user' | 'assistant';
  content: string;
  sources: SourceCitation[] | null;
  created_at: string;
  /** Client-only: the answer is still arriving from the server. */
  streaming?: boolean;
  /** Client-only: the user stopped the answer before it finished. */
  stopped?: boolean;
}

export interface ChatResponse {
  answer: string;
  sources: SourceCitation[];
  conversation_id: string;
  message_id: string;
  no_evidence: boolean;
  provider_unavailable?: boolean;
}

export interface SearchResult {
  document_id: string;
  document_name: string;
  excerpt: string;
  page_number: number | null;
  chunk_index: number;
  score: number;
}

export interface SearchResponse {
  results: SearchResult[];
  query: string;
  search_type: 'semantic' | 'keyword';
}

export interface AppStats {
  total_documents: number;
  completed_documents: number;
  pending_documents: number;
  failed_documents: number;
  total_conversations: number;
}

export interface ProviderStatus {
  provider: string;
  available: boolean;
  model: string;
  error: string | null;
}

export interface AppSettings {
  chunk_size: number;
  chunk_overlap: number;
  retrieval_top_k: number;
  retrieval_score_threshold: number;
  max_upload_size_mb: number;
  allowed_extensions: string[];
  embedding_provider: string;
  llm_provider: string;
  embedding_status: ProviderStatus;
  llm_status: ProviderStatus;
}

export interface HealthResponse {
  status: string;
  database: boolean;
  embedding_provider: ProviderStatus;
  llm_provider: ProviderStatus;
}

export interface PaginationParams {
  page: number;
  page_size: number;
  search?: string;
}
