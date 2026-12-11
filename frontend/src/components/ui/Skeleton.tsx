import { cn } from '@/lib/utils';

interface SkeletonProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?: 'text' | 'rect' | 'circle';
}

export function Skeleton({ variant = 'rect', className, ...props }: SkeletonProps) {
  return (
    <div
      className={cn(
        'animate-pulse bg-gray-200',
        variant === 'circle' && 'rounded-full',
        variant === 'text' && 'rounded h-4',
        variant === 'rect' && 'rounded-lg',
        className,
      )}
      {...props}
    />
  );
}

export function SkeletonCard() {
  return (
    <div className="bg-white rounded-xl border border-gray-200 p-6 space-y-3">
      <Skeleton variant="text" className="w-1/3 h-5" />
      <Skeleton variant="text" className="w-2/3 h-4" />
      <Skeleton variant="text" className="w-1/2 h-4" />
    </div>
  );
}

export function SkeletonRow() {
  return (
    <div className="flex items-center gap-4 py-3 px-4">
      <Skeleton variant="rect" className="h-9 w-9 rounded-lg shrink-0" />
      <div className="flex-1 space-y-2">
        <Skeleton variant="text" className="w-1/3" />
        <Skeleton variant="text" className="w-1/4 h-3" />
      </div>
      <Skeleton variant="text" className="w-16 h-6 rounded-full" />
      <Skeleton variant="text" className="w-20 h-4" />
    </div>
  );
}

export function SkeletonStatsCard() {
  return (
    <div className="bg-white rounded-xl border border-gray-200 p-6">
      <div className="flex items-center gap-3 mb-3">
        <Skeleton variant="rect" className="h-10 w-10 rounded-lg" />
        <Skeleton variant="text" className="w-24 h-4" />
      </div>
      <Skeleton variant="text" className="w-16 h-8 mt-1" />
    </div>
  );
}
