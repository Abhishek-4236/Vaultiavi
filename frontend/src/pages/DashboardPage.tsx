import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight, ArrowUpRight, BookOpen, FileStack, Link2, ShieldCheck, Sparkles, Video } from 'lucide-react'
import { api, apiError, type Resource, type Video as SavedVideo } from '../api'
import { EmptyState, Skeleton } from '../components/Loading'
import { ResourceCard } from '../components/ResourceCard'
import './DashboardPage.css'

interface Stats {
  total_videos: number
  total_resources: number
  counts_by_status: Record<string, number>
  verified_percentage: number
}

export function DashboardPage() {
  const navigate = useNavigate()
  const [url, setUrl] = useState('')
  const stats = useQuery({ queryKey: ['stats'], queryFn: async () => (await api.get<Stats>('/stats')).data })
  const recent = useQuery({
    queryKey: ['recent-resources'],
    queryFn: async () => (await api.get<{ results: Resource[] }>('/vault/resources', { params: { limit: 4, sort: 'created_at' } })).data,
  })
  const videos = useQuery({
    queryKey: ['recent-videos'],
    queryFn: async () => (await api.get<{ results: SavedVideo[] }>('/videos', { params: { limit: 5 } })).data,
  })
  const metrics = [
    { label: 'Saved resources', value: stats.data?.total_resources, icon: FileStack, tone: 'violet', detail: 'In your knowledge library' },
    { label: 'Analyzed content', value: stats.data?.total_videos, icon: Video, tone: 'blue', detail: 'Saved content sources' },
    { label: 'Verified resources', value: stats.data?.counts_by_status.verified ?? (stats.data ? 0 : undefined), icon: ShieldCheck, tone: 'green', detail: stats.data ? `${stats.data.verified_percentage}% of resources` : 'Evidence-backed claims' },
  ]
  return (
    <div className="page-wrap dashboard-page">
      <section className="dashboard-hero">
        <div className="hero-copy">
          <div className="hero-kicker"><Sparkles size={14} /> CONTENT INTELLIGENCE</div>
          <h1>Good to see you.</h1>
          <p>Turn videos, articles and repositories into searchable, evidence-backed knowledge.</p>
          <form className="hero-url" onSubmit={(event) => {
            event.preventDefault()
            navigate('/add?url=' + encodeURIComponent(url.trim()))
          }}>
            <Link2 size={18} aria-hidden="true" />
            <input aria-label="Public content URL" type="url" required value={url} onChange={(event) => setUrl(event.target.value)} placeholder="Paste a public content URL" />
            <button className="hero-submit">Analyze <ArrowRight size={16} /></button>
          </form>
        </div>
        <HeroArtwork />
      </section>
      <section className="dashboard-metrics" aria-label="Vault overview">
        {metrics.map(({ label, value, icon: Icon, tone, detail }) => (
          <article className="metric-card" key={label}>
            <div className={`metric-icon metric-${tone}`}><Icon size={20} /></div>
            <div><span>{label}</span><strong>{stats.isLoading ? '…' : value ?? '—'}</strong><small>{detail}</small></div>
          </article>
        ))}
      </section>
      {stats.isError && <div className="api-error" role="alert">{apiError(stats.error)} <button onClick={() => void stats.refetch()}>Retry</button></div>}
      <div className="dashboard-sections">
        <section className="panel dashboard-recent">
          <div className="section-heading"><div><span className="eyebrow">KNOWLEDGE LIBRARY</span><h2>Recently saved</h2></div><Link className="text-link" to="/vault">View vault <ArrowRight size={15} /></Link></div>
          {recent.isLoading ? <Skeleton rows={2} /> : recent.isError ? <div className="api-error" role="alert">{apiError(recent.error)} <button onClick={() => void recent.refetch()}>Retry</button></div> :
            recent.data?.results.length ? <div className="dashboard-resource-grid">{recent.data.results.map((resource) => <ResourceCard key={resource.id} resource={resource} />)}</div> :
              <EmptyState title="Your library starts here" message="Analyze a public URL or upload a video to save your first resources." action={<Link className="button button-secondary" to="/add">Analyze content <ArrowRight size={15} /></Link>} />}
        </section>
        <aside className="dashboard-side">
          <section className="panel dashboard-sources">
            <div className="section-heading"><div><span className="eyebrow">SOURCE ACTIVITY</span><h2>Recent content</h2></div></div>
            {videos.isLoading ? <Skeleton rows={1} /> : videos.isError ? <div className="api-error" role="alert">{apiError(videos.error)} <button onClick={() => void videos.refetch()}>Retry</button></div> :
              videos.data?.results.length ? <div className="source-list">{videos.data.results.map((video) => (
                <Link key={video.video_id} to={`/videos/${video.video_id}`}><span className="source-icon"><BookOpen size={16} /></span><span><strong>{video.title || video.youtube_video_id}</strong><small>{video.platform}</small></span><ArrowUpRight size={15} /></Link>
              ))}</div> : <p className="dashboard-muted">Your analyzed content will appear here.</p>}
          </section>
          <section className="panel dashboard-guide" id="verification-guide">
            <div className="metric-icon metric-green"><ShieldCheck size={20} /></div>
            <h2>Evidence and verification</h2>
            <p>Claims are checked against available sources. Review the supporting quotes and limitations in each resource.</p>
            <Link className="text-link" to="/verification">Open verification center <ArrowRight size={15} /></Link>
          </section>
        </aside>
      </div>
    </div>
  )
}

function HeroArtwork() {
  return (
    <svg className="hero-artwork" viewBox="0 0 340 250" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id="sheet" x1="60" y1="15" x2="290" y2="220" gradientUnits="userSpaceOnUse">
          <stop stopColor="#B5A4FF" stopOpacity=".48" /><stop offset="1" stopColor="#7964E9" stopOpacity=".08" />
        </linearGradient>
        <linearGradient id="sheetLine" x1="55" y1="25" x2="290" y2="215" gradientUnits="userSpaceOnUse">
          <stop stopColor="#D9D0FF" /><stop offset="1" stopColor="#8D79EF" stopOpacity=".35" />
        </linearGradient>
      </defs>
      <g stroke="url(#sheetLine)" strokeWidth="1.2" fill="url(#sheet)">
        {[54, 36, 18, 0].map((offset) => <path key={offset} d={`M 50 ${83 + offset} L 191 ${25 + offset} Q 200 ${22 + offset} 208 ${27 + offset} L 292 ${78 + offset} Q 302 ${85 + offset} 290 ${91 + offset} L 151 ${150 + offset} Q 143 ${154 + offset} 135 ${148 + offset} L 50 ${97 + offset} Q 39 ${90 + offset} 50 ${83 + offset} Z`} />)}
      </g>
      <g stroke="#DAD1FF" strokeOpacity=".68" strokeWidth="1.5" strokeLinecap="round">
        <path d="M91 88 L158 126 M112 80 L179 118 M133 72 L201 110 M154 63 L222 101 M175 55 L243 92" />
      </g>
      <circle cx="271" cy="37" r="4" fill="#C7B8FF" /><circle cx="37" cy="153" r="3" fill="#A995FF" />
    </svg>
  )
}
