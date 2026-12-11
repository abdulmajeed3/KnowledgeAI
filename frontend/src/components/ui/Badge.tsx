import { cn, getStatusColor } from '@/lib/utils';
import type { DocumentStatus } from '@/types';

type BadgeVariant = 'default' | 'success' | 'warning' | 'error' | 'info' | 'neutral';

interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
  status?: DocumentStatus;
}

const variantClasses: Record<BadgeVariant, string> = {
  default: 'text-indigo-700 bg-indigo-50 ring-indigo-600/20',
  success: 'text-green-700 bg-green-50 ring-green-600/20',
  warning: 'text-amber-700 bg-amber-50 ring-amber-600/20',
  error: 'text-red-700 bg-red-50 ring-red-600/20',
  info: 'text-blue-700 bg-blue-50 ring-blue-600/20',
  neutral: 'text-gray-600 bg-gray-100 ring-gray-500/20',
};

export function Badge({ variant = 'default', status, className, children, ...props }: BadgeProps) {
  const colorClass = status ? getStatusColor(status) : variantClasses[variant];

  return (
    <span
      className={cn(
        'inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset',
        colorClass,
        className,
      )}
      {...props}
    >
      {children}
    </span>
  );
}

export function StatusBadge({ status }: { status: DocumentStatus }) {
  const labels: Record<DocumentStatus, string> = {
    pending: 'Pending',
    processing: 'Processing',
    completed: 'Completed',
    failed: 'Failed',
  };

  return <Badge status={status}>{labels[status]}</Badge>;
}
