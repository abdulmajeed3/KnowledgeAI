import { useCallback, useEffect, useRef, useState } from 'react';
import { documents as documentsApi } from '@/services/api';
import type { Document, DocumentListResponse, PaginationParams } from '@/types';
import { isDocumentProcessing } from '@/lib/utils';

interface UseDocumentsOptions extends Partial<PaginationParams> {
  autoRefresh?: boolean;
}

interface UseDocumentsReturn {
  data: DocumentListResponse | null;
  loading: boolean;
  error: string | null;
  refresh: () => Promise<void>;
  upload: (file: File) => Promise<Document>;
  deleteDocument: (id: string) => Promise<void>;
  retryDocument: (id: string) => Promise<Document>;
}

export function useDocuments(options: UseDocumentsOptions = {}): UseDocumentsReturn {
  const { page = 1, page_size = 20, search, autoRefresh = true } = options;
  const [data, setData] = useState<DocumentListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const fetch = useCallback(async (silent = false) => {
    if (!silent) setLoading(true);
    setError(null);
    try {
      const result = await documentsApi.list({ page, page_size, search });
      setData(result);
    } catch (err) {
      if (!silent) setError(err instanceof Error ? err.message : 'Failed to load documents');
    } finally {
      if (!silent) setLoading(false);
    }
  }, [page, page_size, search]);

  useEffect(() => {
    void fetch();
  }, [fetch]);

  // Poll while any document is processing
  useEffect(() => {
    if (!autoRefresh) return;

    const hasProcessing = data?.items.some((d) => isDocumentProcessing(d.status));

    if (hasProcessing) {
      intervalRef.current = setInterval(() => void fetch(true), 5000);
    }

    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [data, autoRefresh, fetch]);

  const upload = useCallback(async (file: File): Promise<Document> => {
    const doc = await documentsApi.upload(file);
    await fetch(true);
    return doc;
  }, [fetch]);

  const deleteDocument = useCallback(async (id: string): Promise<void> => {
    await documentsApi.delete(id);
    await fetch(true);
  }, [fetch]);

  const retryDocument = useCallback(async (id: string): Promise<Document> => {
    const doc = await documentsApi.retry(id);
    await fetch(true);
    return doc;
  }, [fetch]);

  return {
    data,
    loading,
    error,
    refresh: () => fetch(),
    upload,
    deleteDocument,
    retryDocument,
  };
}
