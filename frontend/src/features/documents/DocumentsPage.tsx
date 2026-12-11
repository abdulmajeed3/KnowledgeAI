import { useState, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { FileText, Upload, Search, Eye, Trash2, RefreshCw } from 'lucide-react';
import { Header } from '@/components/layout/Header';
import { Card } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { StatusBadge } from '@/components/ui/Badge';
import { EmptyState } from '@/components/ui/EmptyState';
import { SkeletonRow } from '@/components/ui/Skeleton';
import { ConfirmDialog } from '@/components/ui/Dialog';
import { useToast } from '@/components/ui/Toast';
import { UploadDialog } from './UploadDialog';
import { useDocuments } from '@/hooks/useDocuments';
import { useAppShellContext } from '@/hooks/useOutletContext';
import { formatBytes, formatRelativeDate, getContentTypeLabel, truncate } from '@/lib/utils';
import type { Document } from '@/types';

function Pagination({
  page,
  pages,
  total,
  pageSize,
  onChange,
}: {
  page: number;
  pages: number;
  total: number;
  pageSize: number;
  onChange: (p: number) => void;
}) {
  if (pages <= 1) return null;
  const start = (page - 1) * pageSize + 1;
  const end = Math.min(page * pageSize, total);

  return (
    <div className="flex items-center justify-between px-4 py-3 border-t border-gray-200">
      <p className="text-sm text-gray-500">
        Showing {start}–{end} of {total}
      </p>
      <div className="flex gap-2">
        <Button
          variant="secondary"
          size="sm"
          disabled={page <= 1}
          onClick={() => onChange(page - 1)}
        >
          Previous
        </Button>
        <Button
          variant="secondary"
          size="sm"
          disabled={page >= pages}
          onClick={() => onChange(page + 1)}
        >
          Next
        </Button>
      </div>
    </div>
  );
}

export function DocumentsPage() {
  const navigate = useNavigate();
  const toast = useToast();
  const { onMenuClick } = useAppShellContext();

  const [searchQuery, setSearchQuery] = useState('');
  const [page, setPage] = useState(1);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<Document | null>(null);
  const [deleting, setDeleting] = useState(false);

  const { data, loading, error, refresh, deleteDocument, retryDocument } = useDocuments({
    page,
    page_size: 20,
    search: searchQuery || undefined,
  });

  const handleSearch = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    setSearchQuery(e.target.value);
    setPage(1);
  }, []);

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await deleteDocument(deleteTarget.id);
      toast.success('Document deleted');
      setDeleteTarget(null);
    } catch {
      toast.error('Failed to delete document');
    } finally {
      setDeleting(false);
    }
  };

  const handleRetry = async (doc: Document) => {
    try {
      await retryDocument(doc.id);
      toast.success('Reprocessing started');
    } catch {
      toast.error('Failed to retry processing');
    }
  };

  return (
    <>
      <Header
        title="Documents"
        subtitle={data ? `${data.total} document${data.total !== 1 ? 's' : ''}` : undefined}
        onMenuClick={onMenuClick}
        actions={
          <Button
            size="sm"
            icon={<Upload className="h-4 w-4" />}
            onClick={() => setUploadOpen(true)}
          >
            Upload
          </Button>
        }
      />

      <div className="p-4 sm:p-6">
        {/* Search bar */}
        <div className="mb-4 max-w-sm">
          <Input
            placeholder="Search documents…"
            value={searchQuery}
            onChange={handleSearch}
            leftIcon={<Search className="h-4 w-4" />}
            aria-label="Search documents"
          />
        </div>

        <Card>
          {error ? (
            <div className="p-6 text-center">
              <p className="text-sm text-red-600 mb-3">{error}</p>
              <Button variant="secondary" size="sm" icon={<RefreshCw className="h-4 w-4" />} onClick={refresh}>
                Retry
              </Button>
            </div>
          ) : loading ? (
            <div className="divide-y divide-gray-50">
              {Array.from({ length: 6 }).map((_, i) => <SkeletonRow key={i} />)}
            </div>
          ) : !data?.items.length ? (
            <EmptyState
              icon={<FileText className="h-8 w-8" />}
              title={searchQuery ? 'No documents match your search' : 'No documents yet'}
              description={
                searchQuery
                  ? 'Try a different search term'
                  : 'Upload your first document to start building your knowledge base'
              }
              action={
                !searchQuery
                  ? {
                      label: 'Upload Document',
                      icon: <Upload className="h-4 w-4" />,
                      onClick: () => setUploadOpen(true),
                    }
                  : undefined
              }
            />
          ) : (
            <>
              {/* Table header */}
              <div className="hidden sm:grid grid-cols-[1fr_80px_80px_120px_140px_100px] gap-4 px-6 py-3 border-b border-gray-100 bg-gray-50/50 rounded-t-xl">
                <span className="text-xs font-semibold text-gray-500 uppercase tracking-wide">Name</span>
                <span className="text-xs font-semibold text-gray-500 uppercase tracking-wide">Type</span>
                <span className="text-xs font-semibold text-gray-500 uppercase tracking-wide">Size</span>
                <span className="text-xs font-semibold text-gray-500 uppercase tracking-wide">Status</span>
                <span className="text-xs font-semibold text-gray-500 uppercase tracking-wide">Uploaded</span>
                <span className="text-xs font-semibold text-gray-500 uppercase tracking-wide">Actions</span>
              </div>

              {/* Rows */}
              <ul className="divide-y divide-gray-50" role="list">
                {data.items.map((doc) => (
                  <li
                    key={doc.id}
                    className="flex flex-col sm:grid sm:grid-cols-[1fr_80px_80px_120px_140px_100px] sm:items-center gap-2 sm:gap-4 px-6 py-4 hover:bg-gray-50/70 transition-colors"
                  >
                    {/* Name */}
                    <div
                      className="flex items-center gap-3 cursor-pointer min-w-0"
                      onClick={() => navigate(`/documents/${doc.id}`)}
                    >
                      <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-50 shrink-0">
                        <FileText className="h-4 w-4 text-indigo-600" />
                      </div>
                      <div className="min-w-0">
                        <p className="text-sm font-medium text-gray-900 truncate">
                          {truncate(doc.original_filename, 45)}
                        </p>
                        {doc.chunk_count > 0 && (
                          <p className="text-xs text-gray-400">{doc.chunk_count} chunks</p>
                        )}
                      </div>
                    </div>

                    {/* Type */}
                    <span className="text-sm text-gray-500">{getContentTypeLabel(doc.content_type)}</span>

                    {/* Size */}
                    <span className="text-sm text-gray-500">{formatBytes(doc.file_size)}</span>

                    {/* Status */}
                    <StatusBadge status={doc.status} />

                    {/* Date */}
                    <span className="text-sm text-gray-400">{formatRelativeDate(doc.created_at)}</span>

                    {/* Actions */}
                    <div className="flex items-center gap-1">
                      <button
                        onClick={() => navigate(`/documents/${doc.id}`)}
                        className="p-1.5 rounded-lg text-gray-400 hover:text-indigo-600 hover:bg-indigo-50 transition-colors"
                        aria-label={`View ${doc.original_filename}`}
                        title="View details"
                      >
                        <Eye className="h-4 w-4" />
                      </button>
                      {doc.status === 'failed' && (
                        <button
                          onClick={() => void handleRetry(doc)}
                          className="p-1.5 rounded-lg text-gray-400 hover:text-amber-600 hover:bg-amber-50 transition-colors"
                          aria-label={`Retry processing ${doc.original_filename}`}
                          title="Retry processing"
                        >
                          <RefreshCw className="h-4 w-4" />
                        </button>
                      )}
                      <button
                        onClick={() => setDeleteTarget(doc)}
                        className="p-1.5 rounded-lg text-gray-400 hover:text-red-600 hover:bg-red-50 transition-colors"
                        aria-label={`Delete ${doc.original_filename}`}
                        title="Delete"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </li>
                ))}
              </ul>

              <Pagination
                page={data.page}
                pages={data.pages}
                total={data.total}
                pageSize={data.page_size}
                onChange={setPage}
              />
            </>
          )}
        </Card>
      </div>

      <UploadDialog
        open={uploadOpen}
        onClose={() => setUploadOpen(false)}
        onSuccess={() => {
          setUploadOpen(false);
          void refresh();
        }}
      />

      <ConfirmDialog
        open={!!deleteTarget}
        onClose={() => setDeleteTarget(null)}
        onConfirm={handleDelete}
        title="Delete document"
        description={`Are you sure you want to delete "${deleteTarget?.original_filename}"? This will permanently remove the document and all its indexed content. This action cannot be undone.`}
        confirmLabel="Delete"
        loading={deleting}
      />
    </>
  );
}
