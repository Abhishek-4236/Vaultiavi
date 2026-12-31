import { ArrowUpRight, BadgeCheck, Bookmark, Sparkles } from 'lucide-react'
import { Link } from 'react-router-dom'
import type { Resource } from '../api'

const labels: Record<string, { text: string; tone: string }> = {
  verified: { text: 'Verified', tone: 'verified' },
  partially_verified: { text: 'Partially verified', tone: 'not-verified' },
  not_verified: { text: 'Useful but not verified', tone: 'not-verified' },
  reachable: { text: 'Useful · not verified', tone: 'not-verified' },
  unverified: { text: 'Useful · not verified', tone: 'not-verified' },
  refuted: { text: 'Misleading', tone: 'refuted' },
  suspected_scam: { text: 'Suspected scam', tone: 'scam' },
  needs_review: { text: 'Needs review', tone: 'review' },
  no_url: { text: 'Needs review', tone: 'review' },
  blocked: { text: 'Needs review', tone: 'review' },
  not_recognized: { text: 'Needs review', tone: 'review' },
  needs_checking: { text: 'Needs review', tone: 'review' },
}

export function StatusBadge({ status }: { status: string | null | undefined }) {
  const display = labels[status ?? ''] ?? { text: status?.replaceAll('_', ' ') || 'Unclassified', tone: 'review' }
  return <span className={`status-badge ${display.tone}`}>{status === 'verified' ? <BadgeCheck size={14} /> : <span className="status-dot" />}{display.text}</span>
}

export function ConfidenceBar({ value }: { value: number | null | undefined }) {
  if (value == null) return <div className="confidence-unavailable">Confidence not provided by backend</div>
  const percent = Math.max(0, Math.min(100, Math.round(value * 100)))
  return <div className="confidence-line"><div className="confidence-track"><span style={{ width: `${percent}%` }} /></div><strong>{percent}%</strong></div>
}

export function ResourceCard({ resource }: { resource: Resource }) {
  return (
    <article className="resource-card">
      <div className="resource-card-top"><span className="category-chip">{resource.category ?? resource.resource_type}</span><StatusBadge status={resource.verification_status} /></div>
      <Link to={`/resources/${resource.id}`} className="resource-title">{resource.name}<ArrowUpRight size={15} /></Link>
      <p className="resource-description">{resource.description || 'No description was returned for this resource.'}</p>
      {resource.claim && <div className="claim-snippet"><Sparkles size={14} /><span>{resource.claim}</span></div>}
      <div className="resource-card-footer"><div className="tag-row">{(resource.tags ?? []).slice(0, 3).map((tag) => <span className="tag" key={tag}>#{tag}</span>)}</div><div className="confidence-mini"><Bookmark size={13} /><ConfidenceBar value={resource.confidence_score} /></div></div>
    </article>
  )
}
