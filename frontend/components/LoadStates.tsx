import { TEXT_LINK } from "@/lib/ui";

interface SkeletonRowsProps {
  label: string;
  rows?: number;
  /** Tailwind height class of one row. */
  height?: string;
}

/** Grey rows shown while a list loads. */
export function SkeletonRows({
  label,
  rows = 3,
  height = "h-12",
}: SkeletonRowsProps) {
  return (
    <div className="flex flex-col gap-2.5" role="status" aria-label={label}>
      {Array.from({ length: rows }, (_, row) => (
        <div
          key={row}
          className={`${height} animate-pulse rounded-lg bg-border`}
        />
      ))}
    </div>
  );
}

interface LoadErrorProps {
  message: string;
  onRetry: () => void;
}

export function LoadError({ message, onRetry }: LoadErrorProps) {
  return (
    <div
      role="alert"
      className="flex flex-wrap items-center gap-3 text-sm text-danger"
    >
      <span>{message}</span>
      <button type="button" onClick={onRetry} className={TEXT_LINK}>
        Try again
      </button>
    </div>
  );
}
