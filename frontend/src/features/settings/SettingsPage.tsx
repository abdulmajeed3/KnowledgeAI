import { useEffect, useState } from 'react';
import { RefreshCw, CheckCircle, XCircle, Settings, Database, Cpu } from 'lucide-react';
import { Header } from '@/components/layout/Header';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/Badge';
import { Skeleton } from '@/components/ui/Skeleton';
import { settings as settingsApi } from '@/services/api';
import type { AppSettings } from '@/types';
import { useAppShellContext } from '@/hooks/useOutletContext';

function ProviderStatusCard({
  title,
  status,
  icon: Icon,
}: {
  title: string;
  status: AppSettings['embedding_status'] | null;
  icon: React.ComponentType<{ className?: string }>;
}) {
  if (!status) {
    return (
      <Card>
        <CardContent className="py-5">
          <Skeleton className="w-full h-20" />
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardContent className="py-5">
        <div className="flex items-start justify-between mb-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-gray-100">
              <Icon className="h-4 w-4 text-gray-600" />
            </div>
            <div>
              <p className="text-sm font-semibold text-gray-900">{title}</p>
              <p className="text-xs text-gray-500 capitalize">{status.provider}</p>
            </div>
          </div>
          {status.available ? (
            <Badge variant="success">
              <CheckCircle className="h-3 w-3 mr-1" /> Available
            </Badge>
          ) : (
            <Badge variant="error">
              <XCircle className="h-3 w-3 mr-1" /> Unavailable
            </Badge>
          )}
        </div>

        <dl className="space-y-1.5">
          <div className="flex items-center justify-between text-sm">
            <dt className="text-gray-500">Model</dt>
            <dd className="font-mono text-xs bg-gray-100 px-2 py-0.5 rounded">{status.model}</dd>
          </div>
          {status.error && (
            <div className="mt-2 text-xs text-red-600 bg-red-50 border border-red-100 rounded px-2 py-1.5">
              {status.error}
            </div>
          )}
        </dl>
      </CardContent>
    </Card>
  );
}

function ConfigRow({ label, value, note }: { label: string; value: React.ReactNode; note?: string }) {
  return (
    <div className="flex items-center justify-between py-3 border-b border-gray-50 last:border-0">
      <div>
        <p className="text-sm font-medium text-gray-700">{label}</p>
        {note && <p className="text-xs text-gray-400 mt-0.5">{note}</p>}
      </div>
      <span className="text-sm text-gray-900 font-mono bg-gray-50 px-2.5 py-1 rounded border border-gray-100">
        {value}
      </span>
    </div>
  );
}

export function SettingsPage() {
  const { onMenuClick } = useAppShellContext();
  const [appSettings, setAppSettings] = useState<AppSettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      const s = await settingsApi.getSettings();
      setAppSettings(s);
      setError(null);
    } catch {
      setError('Failed to load settings. Is the backend running?');
    }
  };

  useEffect(() => {
    setLoading(true);
    load().finally(() => setLoading(false));
   
  }, []);

  const handleRefresh = async () => {
    setRefreshing(true);
    await load();
    setRefreshing(false);
  };

  return (
    <>
      <Header
        title="Settings"
        subtitle="Application configuration and provider status"
        onMenuClick={onMenuClick}
        actions={
          <Button
            variant="secondary"
            size="sm"
            icon={<RefreshCw className={`h-4 w-4 ${refreshing ? 'animate-spin' : ''}`} />}
            onClick={handleRefresh}
            disabled={refreshing}
          >
            Refresh
          </Button>
        }
      />

      <div className="p-4 sm:p-6 space-y-6 max-w-3xl">
        {error && (
          <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
            {error}
          </div>
        )}

        {/* Provider status */}
        <section aria-labelledby="providers-heading">
          <h2 id="providers-heading" className="text-sm font-semibold text-gray-500 uppercase tracking-wide mb-3">
            Provider Status
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <ProviderStatusCard
              title="Embedding Provider"
              status={appSettings?.embedding_status ?? null}
              icon={Database}
            />
            <ProviderStatusCard
              title="Language Model"
              status={appSettings?.llm_status ?? null}
              icon={Cpu}
            />
          </div>
        </section>

        {/* RAG configuration */}
        <section aria-labelledby="rag-heading">
          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <Settings className="h-4 w-4 text-gray-500" />
                <CardTitle>RAG Configuration</CardTitle>
              </div>
            </CardHeader>
            <CardContent>
              {loading ? (
                <div className="space-y-3">
                  {Array.from({ length: 4 }).map((_, i) => (
                    <Skeleton key={i} className="h-10 w-full" />
                  ))}
                </div>
              ) : appSettings ? (
                <>
                  <ConfigRow
                    label="Chunk size"
                    value={`${appSettings.chunk_size} chars`}
                    note="Characters per text chunk when indexing"
                  />
                  <ConfigRow
                    label="Chunk overlap"
                    value={`${appSettings.chunk_overlap} chars`}
                    note="Overlap between adjacent chunks for context continuity"
                  />
                  <ConfigRow
                    label="Retrieval results"
                    value={`Top ${appSettings.retrieval_top_k}`}
                    note="Number of chunks retrieved per query"
                  />
                  <ConfigRow
                    label="Relevance threshold"
                    value={`${appSettings.retrieval_score_threshold}`}
                    note="Minimum similarity score for retrieval (0–1)"
                  />
                </>
              ) : null}
            </CardContent>
          </Card>
        </section>

        {/* Upload settings */}
        <section aria-labelledby="upload-heading">
          <Card>
            <CardHeader>
              <CardTitle>Document Upload</CardTitle>
            </CardHeader>
            <CardContent>
              {loading ? (
                <Skeleton className="h-24 w-full" />
              ) : appSettings ? (
                <>
                  <ConfigRow
                    label="Max file size"
                    value={`${appSettings.max_upload_size_mb} MB`}
                  />
                  <ConfigRow
                    label="Supported formats"
                    value={appSettings.allowed_extensions.map(e => `.${e}`).join(', ')}
                  />
                </>
              ) : null}
            </CardContent>
          </Card>
        </section>

        {/* Info notice */}
        <div className="rounded-xl border border-gray-200 bg-gray-50 p-4 text-sm text-gray-600">
          <p className="font-medium text-gray-700 mb-1">Configuration is server-managed</p>
          <p>
            These settings are configured via environment variables on the server.
            To change them, update your <code className="text-xs bg-white border border-gray-200 px-1 py-0.5 rounded">.env</code> file and restart the backend.
            See the <strong>docs/SETUP.md</strong> file for details.
          </p>
        </div>
      </div>
    </>
  );
}
