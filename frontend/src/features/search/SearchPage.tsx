import { useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { Search, FileText, ExternalLink, Zap, AlignLeft } from 'lucide-react';
import { Header } from '@/components/layout/Header';
import { Card, CardContent } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { Badge } from '@/components/ui/Badge';
import { EmptyState } from '@/components/ui/EmptyState';
import { Spinner } from '@/components/ui/Spinner';
import { useSearch } from '@/hooks/useSearch';
import { useAppShellContext } from '@/hooks/useOutletContext';
import { formatScore, truncate } from '@/lib/utils';

export function SearchPage() {
  const navigate = useNavigate();
  const { onMenuClick } = useAppShellContext();
  const { results, loading, error, query, setQuery, performSearch, clear } = useSearch();
  const inputRef = useRef<HTMLInputElement>(null);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void performSearch();
  };

  return (
    <>
      <Header
        title="Search"
        subtitle="Find information across your knowledge base"
        onMenuClick={onMenuClick}
      />

      <div className="p-4 sm:p-6 space-y-6 max-w-3xl">
        {/* Search form */}
        <form onSubmit={handleSubmit} className="flex gap-3">
          <div className="flex-1">
            <Input
              ref={inputRef}
              placeholder="Search your knowledge base…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              leftIcon={<Search className="h-4 w-4" />}
              aria-label="Search query"
            />
          </div>
          <Button type="submit" disabled={!query.trim()} loading={loading}>
            Search
          </Button>
          {results && (
            <Button variant="ghost" onClick={clear} type="button">
              Clear
            </Button>
          )}
        </form>

        {/* Results */}
        {loading && (
          <div className="flex justify-center py-16">
            <Spinner size="lg" className="text-indigo-600" />
          </div>
        )}

        {error && !loading && (
          <Card>
            <CardContent className="text-center py-10">
              <p className="text-sm text-red-600">{error}</p>
            </CardContent>
          </Card>
        )}

        {results && !loading && (
          <>
            {/* Search type + count */}
            <div className="flex items-center gap-3">
              <div className="flex items-center gap-1.5">
                {results.search_type === 'semantic' ? (
                  <><Zap className="h-4 w-4 text-indigo-500" />
                  <span className="text-sm font-medium text-indigo-700">Semantic search</span></>
                ) : (
                  <><AlignLeft className="h-4 w-4 text-gray-500" />
                  <span className="text-sm font-medium text-gray-600">Keyword search</span></>
                )}
              </div>
              <span className="text-sm text-gray-400">·</span>
              <span className="text-sm text-gray-500">
                {results.results.length} result{results.results.length !== 1 ? 's' : ''} for "{truncate(results.query, 40)}"
              </span>
            </div>

            {results.search_type === 'keyword' && (
              <div className="flex items-start gap-2 text-xs text-amber-700 bg-amber-50 border border-amber-100 rounded-lg p-3">
                <AlignLeft className="h-3.5 w-3.5 shrink-0 mt-0.5" />
                <p>
                  Semantic vector search is not available — using keyword search instead.
                  Configure an embedding provider (Ollama or OpenAI) for better results.
                </p>
              </div>
            )}

            {results.results.length === 0 ? (
              <EmptyState
                icon={<Search className="h-8 w-8" />}
                title="No results found"
                description={`Your knowledge base doesn't contain information matching "${results.query}". Try a different query or upload more documents.`}
              />
            ) : (
              <ul className="space-y-3" role="list">
                {results.results.map((result, i) => (
                  <li key={`${result.document_id}-${i}`}>
                    <Card hoverable>
                      <CardContent className="py-4">
                        {/* Header */}
                        <div className="flex items-start justify-between gap-3 mb-3">
                          <div className="flex items-center gap-2.5 min-w-0">
                            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-50 shrink-0">
                              <FileText className="h-4 w-4 text-indigo-600" />
                            </div>
                            <div className="min-w-0">
                              <p className="text-sm font-medium text-gray-900 truncate">
                                {result.document_name}
                              </p>
                              <div className="flex items-center gap-2 mt-0.5">
                                {result.page_number !== null && (
                                  <span className="text-xs text-gray-400">
                                    Page {result.page_number}
                                  </span>
                                )}
                                <span className="text-xs text-gray-400">
                                  Chunk #{result.chunk_index + 1}
                                </span>
                              </div>
                            </div>
                          </div>
                          <div className="flex items-center gap-2 shrink-0">
                            <Badge variant="default">
                              {formatScore(result.score)}
                            </Badge>
                            <button
                              onClick={() => navigate(`/documents/${result.document_id}`)}
                              className="p-1 rounded-lg text-gray-400 hover:text-indigo-600 hover:bg-indigo-50 transition-colors"
                              aria-label={`View document: ${result.document_name}`}
                              title="View document"
                            >
                              <ExternalLink className="h-4 w-4" />
                            </button>
                          </div>
                        </div>

                        {/* Excerpt */}
                        <blockquote className="text-sm text-gray-600 leading-relaxed bg-gray-50 rounded-lg px-3 py-2 border-l-2 border-indigo-200">
                          {result.excerpt}
                        </blockquote>
                      </CardContent>
                    </Card>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}

        {!results && !loading && !error && (
          <EmptyState
            icon={<Search className="h-8 w-8" />}
            title="Search your knowledge base"
            description="Enter a question or keywords to find relevant information in your uploaded documents."
          />
        )}
      </div>
    </>
  );
}
