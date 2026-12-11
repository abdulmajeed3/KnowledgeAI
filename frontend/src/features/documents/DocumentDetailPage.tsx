import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  FileText,
  RefreshCw,
  Trash2,
  Clock,
  CheckCircle,
  AlertCircle,
  ChevronDown,
  ChevronRight,
} from 'lucide-react';
import { Header } from '@/components/layout/Header';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { StatusBadge } from '@/components/ui/Badge';
import { ConfirmDialog } from '@/components/ui/Dialog';
import { Spinner } from '@/components/ui/Spinner';
import { useToast } from '@/components/ui/Toast';
import { documents as documentsApi, ApiError } from '@/services/api';
import type { Document, DocumentChunk } from '@/types';
import {
  formatBytes,
  formatDate,
  formatRelativeDate,
  getContentTypeLabel,
  isDocumentProcessing,
} from '@/lib/utils';
import { useAppShellContext } from '@/hooks/useOutletContext';

function DetailRow({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-center gap-1 py-3 border-b border-gray-50 last:border-0">
      <dt className="text-sm font-medium text-gray-500 sm:w-40 shrink-0">{label}</dt>
      <dd className="text-sm text-gray-900">{value}</dd>
    </div>
  );
}

export function DocumentDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const toast = useToast();
  const { onMenuClick } = useAppShellContext();

  const [doc, setDoc] = useState<Document | null>(null);
  const [chunks, setChunks] = useState<DocumentChunk[]>([]);
  const [loading, setLoading] = useState(true);
  const [chunksLoading, setChunksLoading] = useState(false);
  const [chunksExpanded, setChunksExpanded] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [retrying, setRetrying] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  useEffect(() => {
    if (!id) return;
    let interval: ReturnType<typeof setInterval> | null = null;

    const load = async () => {
      try {
        const d = await documentsApi.get(id);
        setDoc(d);
        setLoading(false);

        if (isDocumentProcessing(d.status)) {
          interval = setInterval(async () => {
            const updated = await documentsApi.get(id).catch(() => null);
            if (updated) {
              setDoc(updated);
              if (!isDocumentProcessing(updated.status)) {
                if (interval) clearInterval(interval);
              }
            }
          }, 3000);
        }
      } catch (err) {
        const msg = err instanceof ApiError && err.status === 404
          ? 'Document not found'
          : 'Failed to load document';
        setError(msg);
        setLoading(false);
      }
    };

    void load();
    return () => { if (interval) clearInterval(interval); };
  }, [id]);

  const loadChunks = async () => {
    if (!id) return;
    setChunksLoading(true);
    try {
      const c = await documentsApi.getChunks(id);
      setChunks(c);
    } catch {
      toast.error('Failed to load chunks');
    } finally {
      setChunksLoading(false);
    }
  };

  const handleChunksToggle = () => {
    const next = !chunksExpanded;
    setChunksExpanded(next);
    if (next && chunks.length === 0) void loadChunks();
  };

  const handleRetry = async () => {
    if (!id) return;
    setRetrying(true);
    try {
      const updated = await documentsApi.retry(id);
      setDoc(updated);
      toast.success('Reprocessing started');
    } catch {
      toast.error('Failed to start reprocessing');
    } finally {
      setRetrying(false);
    }
  };

  const handleDelete = async () => {
    if (!id) return;
    setDeleting(true);
    try {
      await documentsApi.delete(id);
      toast.success('Document deleted');
      navigate('/documents');
    } catch {
      toast.error('Failed to delete document');
      setDeleting(false);
    }
  };

  return (
    <>
      <Header
        title="Document Details"
        onMenuClick={onMenuClick}
        actions={
          <Button
            variant="ghost"
            size="sm"
            icon={<ArrowLeft className="h-4 w-4" />}
            onClick={() => navigate('/documents')}
          >
            Back
          </Button>
        }
      />

      <div className="p-4 sm:p-6 space-y-4 max-w-3xl">
        {loading ? (
          <Card>
            <CardContent className="flex items-center justify-center py-16">
              <Spinner size="lg" className="text-indigo-600" />
            </CardContent>
          </Card>
        ) : error ? (
          <Card>
            <CardContent className="text-center py-16">
              <AlertCircle className="h-8 w-8 text-red-400 mx-auto mb-3" />
              <p className="text-sm text-red-600">{error}</p>
              <Button
                variant="secondary"
                size="sm"
                className="mt-4"
                onClick={() => navigate('/documents')}
              >
                Back to Documents
              </Button>
            </CardContent>
          </Card>
        ) : doc ? (
          <>
            {/* Main metadata card */}
            <Card>
              <CardHeader>
                <div className="flex items-center gap-3">
                  <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-indigo-50">
                    <FileText className="h-5 w-5 text-indigo-600" />
                  </div>
                  <div className="min-w-0">
                    <CardTitle className="truncate">{doc.original_filename}</CardTitle>
                    <div className="mt-1">
                      <StatusBadge status={doc.status} />
                    </div>
                  </div>
                </div>
                <div className="flex gap-2">
                  {doc.status === 'failed' && (
                    <Button
                      variant="secondary"
                      size="sm"
                      icon={<RefreshCw className="h-4 w-4" />}
                      loading={retrying}
                      onClick={handleRetry}
                    >
                      Retry
                    </Button>
                  )}
                  <Button
                    variant="danger"
                    size="sm"
                    icon={<Trash2 className="h-4 w-4" />}
                    onClick={() => setConfirmDelete(true)}
                  >
                    Delete
                  </Button>
                </div>
              </CardHeader>

              <CardContent>
                {/* Processing indicator */}
                {isDocumentProcessing(doc.status) && (
                  <div className="flex items-center gap-3 mb-6 p-4 rounded-lg bg-blue-50 border border-blue-100">
                    <Spinner size="sm" className="text-blue-600" />
                    <div>
                      <p className="text-sm font-medium text-blue-800">
                        {doc.status === 'pending' ? 'Waiting to process…' : 'Processing document…'}
                      </p>
                      <p className="text-xs text-blue-600 mt-0.5">
                        Extracting text and generating embeddings
                      </p>
                    </div>
                  </div>
                )}

                {/* Error message */}
                {doc.status === 'failed' && doc.error_message && (
                  <div className="flex items-start gap-3 mb-6 p-4 rounded-lg bg-red-50 border border-red-100">
                    <AlertCircle className="h-5 w-5 text-red-500 shrink-0 mt-0.5" />
                    <div>
                      <p className="text-sm font-medium text-red-800">Processing failed</p>
                      <p className="text-xs text-red-600 mt-0.5">{doc.error_message}</p>
                    </div>
                  </div>
                )}

                {/* Success indicator */}
                {doc.status === 'completed' && (
                  <div className="flex items-center gap-3 mb-6 p-4 rounded-lg bg-green-50 border border-green-100">
                    <CheckCircle className="h-5 w-5 text-green-500 shrink-0" />
                    <div>
                      <p className="text-sm font-medium text-green-800">Processing complete</p>
                      <p className="text-xs text-green-600 mt-0.5">
                        {doc.chunk_count} chunk{doc.chunk_count !== 1 ? 's' : ''} indexed
                        {doc.processed_at && ` · ${formatRelativeDate(doc.processed_at)}`}
                      </p>
                    </div>
                  </div>
                )}

                <dl>
                  <DetailRow label="File type" value={getContentTypeLabel(doc.content_type)} />
                  <DetailRow label="File size" value={formatBytes(doc.file_size)} />
                  {doc.page_count !== null && (
                    <DetailRow label="Pages" value={doc.page_count} />
                  )}
                  {doc.word_count !== null && (
                    <DetailRow label="Words" value={doc.word_count.toLocaleString()} />
                  )}
                  {doc.chunk_count > 0 && (
                    <DetailRow label="Indexed chunks" value={doc.chunk_count} />
                  )}
                  <DetailRow label="Uploaded" value={formatDate(doc.created_at)} />
                  {doc.processed_at && (
                    <DetailRow label="Processed" value={formatDate(doc.processed_at)} />
                  )}
                  <DetailRow
                    label="Document ID"
                    value={<code className="text-xs bg-gray-100 px-1.5 py-0.5 rounded">{doc.id}</code>}
                  />
                </dl>
              </CardContent>
            </Card>

            {/* Chunks expansion */}
            {doc.status === 'completed' && doc.chunk_count > 0 && (
              <Card>
                <button
                  className="w-full flex items-center justify-between px-6 py-4 text-left hover:bg-gray-50 transition-colors rounded-xl"
                  onClick={handleChunksToggle}
                  aria-expanded={chunksExpanded}
                >
                  <div className="flex items-center gap-2">
                    <Clock className="h-4 w-4 text-gray-400" />
                    <span className="text-sm font-medium text-gray-700">
                      Indexed chunks ({doc.chunk_count})
                    </span>
                  </div>
                  {chunksExpanded ? (
                    <ChevronDown className="h-4 w-4 text-gray-400" />
                  ) : (
                    <ChevronRight className="h-4 w-4 text-gray-400" />
                  )}
                </button>

                {chunksExpanded && (
                  <div className="border-t border-gray-100 max-h-96 overflow-y-auto">
                    {chunksLoading ? (
                      <div className="flex justify-center py-8">
                        <Spinner size="sm" className="text-indigo-600" />
                      </div>
                    ) : (
                      <ul className="divide-y divide-gray-50">
                        {chunks.map((chunk) => (
                          <li key={chunk.id} className="px-6 py-3">
                            <div className="flex items-center gap-2 mb-1">
                              <span className="text-xs font-medium text-gray-500">
                                Chunk #{chunk.chunk_index + 1}
                              </span>
                              {chunk.page_number !== null && (
                                <span className="text-xs text-gray-400">
                                  · Page {chunk.page_number}
                                </span>
                              )}
                            </div>
                            <p className="text-xs text-gray-600 line-clamp-3">
                              {chunk.content}
                            </p>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                )}
              </Card>
            )}
          </>
        ) : null}
      </div>

      <ConfirmDialog
        open={confirmDelete}
        onClose={() => setConfirmDelete(false)}
        onConfirm={handleDelete}
        title="Delete document"
        description={`Delete "${doc?.original_filename}"? This will remove the document and all its indexed content. This action cannot be undone.`}
        confirmLabel="Delete"
        loading={deleting}
      />
    </>
  );
}
