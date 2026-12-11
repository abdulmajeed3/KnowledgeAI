import { clsx, type ClassValue } from 'clsx';
import type { DocumentStatus } from '@/types';

export function cn(...inputs: ClassValue[]): string {
  return clsx(inputs);
}

export function formatBytes(bytes: number): string {
  if (bytes === 0) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(1))} ${sizes[i]}`;
}

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function formatRelativeDate(iso: string): string {
  const now = Date.now();
  const then = new Date(iso).getTime();
  const diffMs = now - then;
  const diffSec = Math.floor(diffMs / 1000);
  const diffMin = Math.floor(diffSec / 60);
  const diffHr = Math.floor(diffMin / 60);
  const diffDay = Math.floor(diffHr / 24);

  if (diffSec < 60) return 'just now';
  if (diffMin < 60) return `${diffMin}m ago`;
  if (diffHr < 24) return `${diffHr}h ago`;
  if (diffDay === 1) return 'yesterday';
  if (diffDay < 7) return `${diffDay}d ago`;
  return formatDate(iso);
}

export function truncate(str: string, length: number): string {
  if (str.length <= length) return str;
  return `${str.slice(0, length - 1)}…`;
}

export function getStatusColor(status: DocumentStatus): string {
  switch (status) {
    case 'pending':
      return 'text-amber-700 bg-amber-50 ring-amber-600/20';
    case 'processing':
      return 'text-blue-700 bg-blue-50 ring-blue-600/20';
    case 'completed':
      return 'text-green-700 bg-green-50 ring-green-600/20';
    case 'failed':
      return 'text-red-700 bg-red-50 ring-red-600/20';
  }
}

export function getContentTypeLabel(contentType: string): string {
  const map: Record<string, string> = {
    'application/pdf': 'PDF',
    'text/plain': 'TXT',
    'text/markdown': 'Markdown',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'DOCX',
    'text/x-markdown': 'Markdown',
  };
  return map[contentType] ?? contentType.split('/')[1]?.toUpperCase() ?? 'Unknown';
}

export function generateConversationTitle(question: string): string {
  return truncate(question.trim(), 60);
}

export function formatScore(score: number): string {
  return `${Math.round(score * 100)}%`;
}

export function isDocumentProcessing(status: DocumentStatus): boolean {
  return status === 'pending' || status === 'processing';
}

export function getFileExtension(filename: string): string {
  return filename.split('.').pop()?.toLowerCase() ?? '';
}

const ALLOWED_EXTENSIONS = ['pdf', 'txt', 'md', 'docx'];

export function validateFileExtension(filename: string): string | null {
  const ext = getFileExtension(filename);
  if (!ALLOWED_EXTENSIONS.includes(ext)) {
    return `File type ".${ext}" is not supported. Allowed types: ${ALLOWED_EXTENSIONS.map(e => `.${e}`).join(', ')}`;
  }
  return null;
}
