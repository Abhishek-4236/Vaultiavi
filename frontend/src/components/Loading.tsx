export function Skeleton({ rows = 3 }: { rows?: number }) {
  return <div className="skeleton-list" aria-label="Loading">
    {Array.from({ length: rows }, (_, index) => <div className="skeleton-card" key={index}><div className="skeleton-line short" /><div className="skeleton-line" /><div className="skeleton-line medium" /></div>)}
  </div>
}

export function EmptyState({ title, message, action }: { title: string; message: string; action?: React.ReactNode }) {
  return <div className="empty-state"><div className="empty-icon">✳</div><h3>{title}</h3><p>{message}</p>{action}</div>
}
