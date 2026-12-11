import type {
  AppSettings,
  AppStats,
  ChatResponse,
  Conversation,
  ConversationListResponse,
  Document,
  DocumentChunk,
  DocumentListResponse,
  HealthResponse,
  Message,
  PaginationParams,
  SearchResponse,
  SourceCitation,
} from '@/types';

// Uses relative path so Vite's proxy forwards /api → localhost:8000 in development.
// Set VITE_API_URL to an absolute URL only when deploying to a different host.
const BASE_URL = (import.meta.env['VITE_API_URL'] as string | undefined) ?? '/api/v1';

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly detail: string,
  ) {
    super(detail);
    this.name = 'ApiError';
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const isFormData = init?.body instanceof FormData;
  const headers: HeadersInit = isFormData
    ? { ...(init?.headers ?? {}) }
    : { 'Content-Type': 'application/json', ...(init?.headers ?? {}) };

  const res = await fetch(`${BASE_URL}${path}`, { ...init, headers });

  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText })) as { detail?: string };
    throw new ApiError(res.status, body.detail ?? res.statusText);
  }

  if (res.status === 204) {
    return undefined as T;
  }

  return res.json() as Promise<T>;
}

function buildQuery(params: Record<string, string | number | boolean | undefined>): string {
  const q = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== '') {
      q.set(key, String(value));
    }
  }
  const s = q.toString();
  return s ? `?${s}` : '';
}

// ── Health ─────────────────────────────────────────────────────────────────

export const health = {
  getHealth: () => request<HealthResponse>('/health'),
};

// ── Stats ──────────────────────────────────────────────────────────────────

export const stats = {
  getStats: () => request<AppStats>('/stats'),
};

// ── Documents ─────────────────────────────────────────────────────────────

export const documents = {
  list: (params: Partial<PaginationParams> = {}) => {
    const { page = 1, page_size = 20, search } = params;
    return request<DocumentListResponse>(
      `/documents${buildQuery({ page, page_size, search })}`,
    );
  },

  upload: (file: File) => {
    const form = new FormData();
    form.append('file', file);
    return request<Document>('/documents', { method: 'POST', body: form });
  },

  get: (id: string) => request<Document>(`/documents/${id}`),

  delete: (id: string) => request<void>(`/documents/${id}`, { method: 'DELETE' }),

  retry: (id: string) => request<Document>(`/documents/${id}/retry`, { method: 'POST' }),

  getChunks: (id: string) => request<DocumentChunk[]>(`/documents/${id}/chunks`),
};

// ── Server-Sent Events ─────────────────────────────────────────────────────

export interface ChatStreamHandlers {
  /** Called when the server accepts the question (it is saved from this point on). */
  onOpen?: () => void;
  /** Called once, as soon as retrieval has picked the evidence. */
  onSources?: (sources: SourceCitation[]) => void;
  /** Called for each piece of answer text, in order. */
  onToken: (text: string) => void;
}

interface SseEvent {
  event: string;
  data: string;
}

/** Split an SSE text buffer into complete events, returning the unparsed remainder. */
export function parseSseBuffer(buffer: string): { events: SseEvent[]; rest: string } {
  const normalized = buffer.replace(/\r\n?/g, '\n');
  const blocks = normalized.split('\n\n');
  const rest = blocks.pop() ?? '';
  const events: SseEvent[] = [];
  for (const block of blocks) {
    let event = 'message';
    const data: string[] = [];
    for (const line of block.split('\n')) {
      if (line.startsWith('event:')) event = line.slice(6).trim();
      else if (line.startsWith('data:')) data.push(line.slice(5).replace(/^ /, ''));
    }
    if (data.length > 0) events.push({ event, data: data.join('\n') });
  }
  return { events, rest };
}

/**
 * POST a question and read the answer as it streams. EventSource only supports GET,
 * so this reads the response body directly. Resolves with the final `done` payload.
 * Aborting `signal` rejects with an AbortError; the server then saves what it has.
 */
async function streamChat(
  path: string,
  body: unknown,
  handlers: ChatStreamHandlers,
  signal?: AbortSignal,
): Promise<ChatResponse> {
  const res = await fetch(`${BASE_URL}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
    body: JSON.stringify(body),
    signal,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText })) as { detail?: string };
    throw new ApiError(res.status, err.detail ?? res.statusText);
  }
  if (!res.body) {
    throw new ApiError(0, 'Streaming is not supported by this browser.');
  }
  handlers.onOpen?.();

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  try {
    for (;;) {
      const { value, done } = await reader.read();
      buffer += decoder.decode(value, { stream: !done });
      const parsed = parseSseBuffer(done ? `${buffer}\n\n` : buffer);
      buffer = parsed.rest;

      for (const { event, data } of parsed.events) {
        const payload: unknown = JSON.parse(data);
        switch (event) {
          case 'sources':
            handlers.onSources?.((payload as { sources: SourceCitation[] }).sources);
            break;
          case 'token':
            handlers.onToken((payload as { content: string }).content);
            break;
          case 'done':
            return payload as ChatResponse;
          case 'error':
            throw new ApiError(500, (payload as { detail: string }).detail);
          default:
            break; // ignore unknown events, as the SSE spec intends
        }
      }

      if (done) break;
    }
  } finally {
    reader.releaseLock();
  }

  throw new ApiError(0, 'The answer stream ended unexpectedly.');
}

// ── Conversations ──────────────────────────────────────────────────────────

export const conversations = {
  list: () => request<ConversationListResponse>('/conversations'),

  create: (title?: string) =>
    request<Conversation>('/conversations', {
      method: 'POST',
      body: JSON.stringify({ title: title ?? null }),
    }),

  get: (id: string) => request<Conversation>(`/conversations/${id}`),

  rename: (id: string, title: string) =>
    request<Conversation>(`/conversations/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ title }),
    }),

  delete: (id: string) =>
    request<void>(`/conversations/${id}`, { method: 'DELETE' }),

  getMessages: (id: string) =>
    request<Message[]>(`/conversations/${id}/messages`),

  sendMessage: (id: string, question: string) =>
    request<ChatResponse>(`/conversations/${id}/messages`, {
      method: 'POST',
      body: JSON.stringify({ question }),
    }),

  streamMessage: (
    id: string,
    question: string,
    handlers: ChatStreamHandlers,
    signal?: AbortSignal,
  ) => streamChat(`/conversations/${id}/messages/stream`, { question }, handlers, signal),
};

// ── Search ─────────────────────────────────────────────────────────────────

export const search = {
  search: (query: string, limit = 10) =>
    request<SearchResponse>('/search', {
      method: 'POST',
      body: JSON.stringify({ query, limit }),
    }),
};

// ── Settings ───────────────────────────────────────────────────────────────

export const settings = {
  getSettings: () => request<AppSettings>('/settings'),
};
