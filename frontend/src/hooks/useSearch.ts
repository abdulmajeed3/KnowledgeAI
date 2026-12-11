import { useCallback, useState } from 'react';
import { search as searchApi } from '@/services/api';
import type { SearchResponse } from '@/types';

interface UseSearchReturn {
  results: SearchResponse | null;
  loading: boolean;
  error: string | null;
  query: string;
  setQuery: (q: string) => void;
  performSearch: (q?: string) => Promise<void>;
  clear: () => void;
}

export function useSearch(): UseSearchReturn {
  const [results, setResults] = useState<SearchResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState('');

  const performSearch = useCallback(async (q?: string) => {
    const term = q ?? query;
    if (!term.trim()) return;

    setLoading(true);
    setError(null);
    try {
      const res = await searchApi.search(term.trim(), 10);
      setResults(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Search failed');
    } finally {
      setLoading(false);
    }
  }, [query]);

  const clear = useCallback(() => {
    setResults(null);
    setQuery('');
    setError(null);
  }, []);

  return { results, loading, error, query, setQuery, performSearch, clear };
}
