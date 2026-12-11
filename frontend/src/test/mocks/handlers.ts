import { http, HttpResponse } from 'msw';
import type { AppSettings, AppStats, ChatResponse, Conversation, ConversationListResponse, Document, DocumentListResponse, HealthResponse, Message, SearchResponse } from '@/types';

// Match any origin: the client uses the relative /api/v1 base URL.
const BASE = '*/api/v1';

const mockDocument: Document = {
  id: 'doc-1',
  original_filename: 'project-spec.pdf',
  content_type: 'application/pdf',
  file_size: 204800,
  status: 'completed',
  error_message: null,
  page_count: 12,
  word_count: 3450,
  processed_at: '2024-01-15T10:30:00Z',
  chunk_count: 24,
  created_at: '2024-01-15T10:00:00Z',
  updated_at: '2024-01-15T10:30:00Z',
};

const mockConversation: Conversation = {
  id: 'conv-1',
  title: 'What is the authentication process?',
  created_at: '2024-01-15T11:00:00Z',
  updated_at: '2024-01-15T11:05:00Z',
};

const mockStats: AppStats = {
  total_documents: 3,
  completed_documents: 2,
  pending_documents: 0,
  failed_documents: 1,
  total_conversations: 5,
};

const mockDocumentList: DocumentListResponse = {
  items: [mockDocument],
  total: 1,
  page: 1,
  page_size: 20,
  pages: 1,
};

const mockConversationList: ConversationListResponse = {
  items: [mockConversation],
  total: 1,
};

const mockMessages: Message[] = [
  {
    id: 'msg-1',
    conversation_id: 'conv-1',
    role: 'user',
    content: 'What is the authentication process?',
    sources: null,
    created_at: '2024-01-15T11:00:00Z',
  },
  {
    id: 'msg-2',
    conversation_id: 'conv-1',
    role: 'assistant',
    content: 'Based on the documentation, the authentication process uses JWT tokens...',
    sources: [
      {
        document_id: 'doc-1',
        document_name: 'project-spec.pdf',
        excerpt: 'Authentication uses JWT tokens with a 24-hour expiry.',
        page_number: 5,
        chunk_index: 3,
        relevance_score: 0.92,
      },
    ],
    created_at: '2024-01-15T11:00:30Z',
  },
];

const mockSettings: AppSettings = {
  chunk_size: 512,
  chunk_overlap: 64,
  retrieval_top_k: 5,
  retrieval_score_threshold: 0.3,
  max_upload_size_mb: 50,
  allowed_extensions: ['pdf', 'txt', 'md', 'docx'],
  embedding_provider: 'ollama',
  llm_provider: 'ollama',
  embedding_status: {
    provider: 'ollama',
    available: true,
    model: 'nomic-embed-text',
    error: null,
  },
  llm_status: {
    provider: 'ollama',
    available: true,
    model: 'llama3.2',
    error: null,
  },
};

const mockHealth: HealthResponse = {
  status: 'healthy',
  database: true,
  embedding_provider: mockSettings.embedding_status,
  llm_provider: mockSettings.llm_status,
};

const mockSearchResponse: SearchResponse = {
  results: [
    {
      document_id: 'doc-1',
      document_name: 'project-spec.pdf',
      excerpt: 'Authentication uses JWT tokens with a 24-hour expiry.',
      page_number: 5,
      chunk_index: 3,
      score: 0.89,
    },
  ],
  query: 'authentication',
  search_type: 'semantic',
};

const mockChatResponse: ChatResponse = {
  answer: 'Based on the documentation, authentication uses JWT tokens...',
  sources: mockMessages[1].sources ?? [],
  conversation_id: 'conv-1',
  message_id: 'msg-3',
  no_evidence: false,
};

/** Build a text/event-stream response. Pass `keepOpen` to leave the stream open
 * after the listed events, like a model that is still generating. */
export function sseResponse(
  events: Array<[string, unknown]>,
  { keepOpen = false }: { keepOpen?: boolean } = {},
): Response {
  const encoder = new TextEncoder();
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const [event, data] of events) {
        controller.enqueue(encoder.encode(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`));
      }
      if (!keepOpen) controller.close();
    },
  });
  return new HttpResponse(stream, { headers: { 'Content-Type': 'text/event-stream' } });
}

export const handlers = [
  http.get(`${BASE}/health`, () => HttpResponse.json(mockHealth)),

  http.get(`${BASE}/stats`, () => HttpResponse.json(mockStats)),

  http.get(`${BASE}/documents`, () => HttpResponse.json(mockDocumentList)),

  http.get(`${BASE}/documents/doc-1`, () => HttpResponse.json(mockDocument)),

  http.get(`${BASE}/documents/doc-missing`, () =>
    HttpResponse.json({ detail: 'Document not found' }, { status: 404 }),
  ),

  http.post(`${BASE}/documents`, () =>
    HttpResponse.json({ ...mockDocument, id: 'doc-new', status: 'pending' }, { status: 201 }),
  ),

  http.delete(`${BASE}/documents/:id`, () => new HttpResponse(null, { status: 204 })),

  http.post(`${BASE}/documents/:id/retry`, () =>
    HttpResponse.json({ ...mockDocument, status: 'pending' }),
  ),

  http.get(`${BASE}/documents/:id/chunks`, () => HttpResponse.json([])),

  http.get(`${BASE}/conversations`, () => HttpResponse.json(mockConversationList)),

  http.post(`${BASE}/conversations`, () =>
    HttpResponse.json({ ...mockConversation, id: 'conv-new', title: 'New conversation' }, { status: 201 }),
  ),

  http.get(`${BASE}/conversations/:id`, () => HttpResponse.json(mockConversation)),

  http.patch(`${BASE}/conversations/:id`, async ({ request }) => {
    const body = await request.json() as { title: string };
    return HttpResponse.json({ ...mockConversation, title: body.title });
  }),

  http.delete(`${BASE}/conversations/:id`, () => new HttpResponse(null, { status: 204 })),

  http.get(`${BASE}/conversations/:id/messages`, () => HttpResponse.json(mockMessages)),

  http.post(`${BASE}/conversations/:id/messages`, () =>
    HttpResponse.json(mockChatResponse),
  ),

  http.post(`${BASE}/conversations/:id/messages/stream`, () =>
    sseResponse([
      ['sources', { sources: mockChatResponse.sources }],
      ['token', { content: 'Based on the documentation, ' }],
      ['token', { content: 'authentication uses JWT tokens...' }],
      ['done', mockChatResponse],
    ]),
  ),

  http.post(`${BASE}/search`, () => HttpResponse.json(mockSearchResponse)),

  http.get(`${BASE}/settings`, () => HttpResponse.json(mockSettings)),
];
