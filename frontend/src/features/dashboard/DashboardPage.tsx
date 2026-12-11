import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  FileText,
  CheckCircle,
  Clock,
  AlertCircle,
  MessageSquare,
  Upload,
  Plus,
} from 'lucide-react';
import { Header } from '@/components/layout/Header';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { StatusBadge } from '@/components/ui/Badge';
import { EmptyState } from '@/components/ui/EmptyState';
import { SkeletonStatsCard, SkeletonRow } from '@/components/ui/Skeleton';
import { useToast } from '@/components/ui/Toast';
import { UploadDialog } from '@/features/documents/UploadDialog';
import { documents as documentsApi, stats as statsApi, conversations as convsApi } from '@/services/api';
import type { AppStats, Document, Conversation } from '@/types';
import { formatBytes, formatRelativeDate, truncate } from '@/lib/utils';
import { useAppShellContext } from '@/hooks/useOutletContext';

interface StatCardProps {
  icon: React.ComponentType<{ className?: string }>;
  label: string;
  value: number;
  color: string;
  loading: boolean;
}

function StatCard({ icon: Icon, label, value, color, loading }: StatCardProps) {
  if (loading) return <SkeletonStatsCard />;
  return (
    <Card>
      <CardContent className="py-5">
        <div className="flex items-center gap-3 mb-3">
          <div className={`flex h-10 w-10 items-center justify-center rounded-lg ${color}`}>
            <Icon className="h-5 w-5 text-white" />
          </div>
          <span className="text-sm font-medium text-gray-500">{label}</span>
        </div>
        <p className="text-3xl font-bold text-gray-900">{value}</p>
      </CardContent>
    </Card>
  );
}

export function DashboardPage() {
  const navigate = useNavigate();
  const toast = useToast();
  const { onMenuClick } = useAppShellContext();

  const [stats, setStats] = useState<AppStats | null>(null);
  const [recentDocs, setRecentDocs] = useState<Document[]>([]);
  const [recentConvs, setRecentConvs] = useState<Conversation[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploadOpen, setUploadOpen] = useState(false);

  useEffect(() => {
    async function load() {
      setLoading(true);
      try {
        const [s, docs, convs] = await Promise.all([
          statsApi.getStats(),
          documentsApi.list({ page: 1, page_size: 5 }),
          convsApi.list(),
        ]);
        setStats(s);
        setRecentDocs(docs.items);
        setRecentConvs(convs.items.slice(0, 5));
      } catch {
        toast.error('Failed to load dashboard data');
      } finally {
        setLoading(false);
      }
    }
    void load();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleUploadSuccess = () => {
    setUploadOpen(false);
    // Reload dashboard
    void (async () => {
      const [s, docs] = await Promise.all([
        statsApi.getStats(),
        documentsApi.list({ page: 1, page_size: 5 }),
      ]);
      setStats(s);
      setRecentDocs(docs.items);
    })();
  };

  const statsCards = [
    { icon: FileText, label: 'Total Documents', value: stats?.total_documents ?? 0, color: 'bg-indigo-600' },
    { icon: CheckCircle, label: 'Processed', value: stats?.completed_documents ?? 0, color: 'bg-green-600' },
    { icon: Clock, label: 'Pending', value: stats?.pending_documents ?? 0, color: 'bg-amber-500' },
    { icon: AlertCircle, label: 'Failed', value: stats?.failed_documents ?? 0, color: 'bg-red-500' },
    { icon: MessageSquare, label: 'Conversations', value: stats?.total_conversations ?? 0, color: 'bg-blue-600' },
  ];

  const isEmpty = !loading && (stats?.total_documents ?? 0) === 0;

  return (
    <>
      <Header
        title="Dashboard"
        subtitle="Overview of your knowledge base"
        onMenuClick={onMenuClick}
        actions={
          <div className="flex gap-2">
            <Button
              variant="secondary"
              size="sm"
              icon={<Upload className="h-4 w-4" />}
              onClick={() => setUploadOpen(true)}
            >
              Upload
            </Button>
            <Button
              size="sm"
              icon={<Plus className="h-4 w-4" />}
              onClick={() => navigate('/chat')}
            >
              New Chat
            </Button>
          </div>
        }
      />

      <div className="p-4 sm:p-6 space-y-6">
        {/* Stats grid */}
        <section aria-label="Statistics">
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-4">
            {statsCards.map((card) => (
              <StatCard key={card.label} {...card} loading={loading} />
            ))}
          </div>
        </section>

        {isEmpty ? (
          <EmptyState
            icon={<FileText className="h-8 w-8" />}
            title="Your knowledge base is empty"
            description="Upload your first document to get started. KnowledgeAI will process it and make it searchable."
            action={{
              label: 'Upload Document',
              icon: <Upload className="h-4 w-4" />,
              onClick: () => setUploadOpen(true),
            }}
          />
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Recent Documents */}
            <Card>
              <CardHeader>
                <CardTitle>Recent Documents</CardTitle>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => navigate('/documents')}
                >
                  View all
                </Button>
              </CardHeader>
              {loading ? (
                <CardContent className="divide-y divide-gray-50 p-0">
                  {Array.from({ length: 4 }).map((_, i) => <SkeletonRow key={i} />)}
                </CardContent>
              ) : recentDocs.length === 0 ? (
                <CardContent>
                  <p className="text-sm text-gray-500 text-center py-4">No documents yet</p>
                </CardContent>
              ) : (
                <ul className="divide-y divide-gray-50">
                  {recentDocs.map((doc) => (
                    <li
                      key={doc.id}
                      className="flex items-center gap-3 px-6 py-3 hover:bg-gray-50 transition-colors cursor-pointer"
                      onClick={() => navigate(`/documents/${doc.id}`)}
                    >
                      <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-50 shrink-0">
                        <FileText className="h-4 w-4 text-indigo-600" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-medium text-gray-900 truncate">
                          {truncate(doc.original_filename, 40)}
                        </p>
                        <p className="text-xs text-gray-400">
                          {formatBytes(doc.file_size)} · {formatRelativeDate(doc.created_at)}
                        </p>
                      </div>
                      <StatusBadge status={doc.status} />
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            {/* Recent Conversations */}
            <Card>
              <CardHeader>
                <CardTitle>Recent Conversations</CardTitle>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => navigate('/chat')}
                >
                  View all
                </Button>
              </CardHeader>
              {loading ? (
                <CardContent className="divide-y divide-gray-50 p-0">
                  {Array.from({ length: 4 }).map((_, i) => <SkeletonRow key={i} />)}
                </CardContent>
              ) : recentConvs.length === 0 ? (
                <CardContent>
                  <div className="text-center py-4">
                    <p className="text-sm text-gray-500 mb-3">No conversations yet</p>
                    <Button
                      size="sm"
                      icon={<Plus className="h-4 w-4" />}
                      onClick={() => navigate('/chat')}
                    >
                      Start a conversation
                    </Button>
                  </div>
                </CardContent>
              ) : (
                <ul className="divide-y divide-gray-50">
                  {recentConvs.map((conv) => (
                    <li
                      key={conv.id}
                      className="flex items-center gap-3 px-6 py-3 hover:bg-gray-50 transition-colors cursor-pointer"
                      onClick={() => navigate(`/chat/${conv.id}`)}
                    >
                      <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-50 shrink-0">
                        <MessageSquare className="h-4 w-4 text-blue-600" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-medium text-gray-900 truncate">
                          {truncate(conv.title, 50)}
                        </p>
                        <p className="text-xs text-gray-400">
                          {formatRelativeDate(conv.updated_at)}
                        </p>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
        )}
      </div>

      <UploadDialog
        open={uploadOpen}
        onClose={() => setUploadOpen(false)}
        onSuccess={handleUploadSuccess}
      />
    </>
  );
}
