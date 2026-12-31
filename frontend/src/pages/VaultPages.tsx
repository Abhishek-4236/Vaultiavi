import { useEffect, useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { toast } from 'sonner'
import {
  ArrowDown, ArrowLeft, ArrowRight, ArrowUpRight, Check, ChevronLeft, ChevronRight,
  Download, ExternalLink, FileQuestion, Filter, History, Lightbulb, LoaderCircle,
  MessageCircle, Pencil, Plus, Search, ShieldAlert, Sparkles, Trash2, Video as VideoIcon,
  X,
} from 'lucide-react'
import { api, apiError, isSafeLink, type Collection, type Evidence, type Resource, type Video } from '../api'
import { EmptyState, Skeleton } from '../components/Loading'
import { ConfidenceBar, ResourceCard, StatusBadge } from '../components/ResourceCard'

const categories = ['github_repo', 'ai_tool', 'api', 'course', 'internship', 'competition', 'product', 'prompt', 'website', 'documentation', 'project_idea', 'learning_platform', 'other']
const statusOptions = ['verified', 'partially_verified', 'not_verified', 'refuted', 'suspected_scam', 'needs_review']

interface PageResult { total: number; limit: number; offset: number; results: Resource[] }
interface VerificationRun { id: number; label: string; confidence: number; explanation: string; evidence: Evidence[]; created_at: string }
interface AskResponse {
  question: string
  answer: string
  search_mode?: 'semantic' | 'keyword'
  sources: { id: string; source_type: string; label: string; source_url: string | null; excerpt: string; similarity: number | null }[]
  top_videos: {
    video_id: number; title: string; summary: string; thumbnail_url: string | null; platform?: string; url?: string
    matching_resources: { id: number; name: string; label: string; confidence: number | null }[]
    reason: string
  }[]
}

export function VideoPage() {
  const { id = '' } = useParams()
  const videoId = Number(id)
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const removeVideo = useMutation({
    mutationFn: () => api.delete(`/videos/${videoId}`),
    onSuccess: () => {
      void queryClient.invalidateQueries()
      toast.success('Saved content removed.')
      navigate('/library')
    },
    onError: (error) => toast.error(apiError(error)),
  })
  const video = useQuery({ queryKey: ['video', videoId], queryFn: async () => (await api.get<Video>(`/videos/${videoId}`)).data, enabled: Number.isFinite(videoId) })
  const resources = useQuery({ queryKey: ['video-resources', videoId], queryFn: async () => (await api.get<Resource[]>(`/videos/${videoId}/resources`)).data, enabled: Number.isFinite(videoId) })
  if (video.isLoading) return <PageLoading />
  if (video.isError || !video.data) return <ApiError message={apiError(video.error)} />
  return (
    <div className="page-wrap">
      <Link to="/vault" className="back-link"><ArrowLeft size={15} /> Back to your vault</Link>
      <PageIntro eyebrow={`${video.data.platform.toUpperCase()} · SAVED CONTENT`} title={video.data.title || video.data.youtube_video_id} description={video.data.summary || 'No summary was saved.'} />
      <div className="video-result-thumbnail"><AuthThumbnail videoId={videoId} /></div>
      <div className="video-meta-row">
        <span className="meta-chip"><VideoIcon size={14} /> {video.data.platform}</span>
        {video.data.caption_match !== null && <span className={`meta-chip ${video.data.caption_match ? 'match-good' : 'match-warning'}`}>{video.data.caption_match ? 'Captions match audio' : 'Caption/audio mismatch'}{video.data.caption_similarity != null ? ` · ${Math.round(video.data.caption_similarity * 100)}%` : ''}</span>}
        {video.data.url && isSafeLink(video.data.url) && <a className="meta-chip external-chip" href={video.data.url} target="_blank" rel="noopener noreferrer">Original source <ExternalLink size={13} /></a>}
        <button className="button button-secondary" disabled={removeVideo.isPending} onClick={() => {
          if (window.confirm('Remove this saved content and its extracted resources?')) removeVideo.mutate()
        }}><Trash2 size={15} /> Remove content</button>
      </div>
      {video.data.analysis_metadata?.content_type && <section className="panel section-block recent-panel">
        <h2>{['youtube', 'instagram', 'upload'].includes(video.data.platform) ? 'Video and link checks' : 'Content details'}</h2>
        <p>Content type · {humanize(video.data.analysis_metadata.content_type)}</p>
        {video.data.analysis_metadata.visual_review && <p>Visual style · {humanize(video.data.analysis_metadata.visual_review.visual_style || 'unclear')}</p>}
        {['youtube', 'instagram', 'upload'].includes(video.data.platform) && <p>Links detected · {video.data.analysis_metadata.detected_link_count ?? 0}</p>}
        {video.data.analysis_metadata.link_request === 'follow_or_comment' && <p className="field-hint">
          The creator asks viewers to follow or comment for a link. VaultAvi cannot access private messages or assume a hidden link exists.
        </p>}
        {['youtube', 'instagram', 'upload'].includes(video.data.platform) && !video.data.analysis_metadata.detected_link_count && <p className="field-hint">No link was found in the analyzed material. A claim without a source needs review.</p>}
        {video.data.analysis_metadata.platform_details && Object.entries(video.data.analysis_metadata.platform_details).filter(([, value]) => value != null).map(([key, value]) => <p key={key}>{humanize(key)} · {value}</p>)}
      </section>}
      {video.data.analysis_metadata?.visual_review && (() => {
        const review = video.data.analysis_metadata.visual_review
        return <section className="panel section-block recent-panel">
          <h2>What the video showed</h2>
          <p className="field-hint">These comparisons use sampled frames and available speech and captions. They do not establish whether a claim is true.</p>
          {[
            ['Cover vs video', review.cover_vs_video, review.cover_notes],
            ['Speech vs subtitles', review.speech_vs_captions, review.speech_notes],
            ['Post caption vs video', review.post_caption_vs_video, review.post_caption_notes],
          ].map(([label, status, note]) => <div className="how-step" key={label}>
            <span>{status === 'consistent' ? '✓' : status === 'different' ? '!' : '–'}</span>
            <div><strong>{label} · {humanize(status)}</strong><p>{note}</p></div>
          </div>)}
          {review.discrepancies.length > 0 && <><h3>Differences found</h3><ul>{review.discrepancies.map((item, index) => <li key={index}>{item}</li>)}</ul></>}
          {review.frame_observations.length > 0 && <><h3>Sampled frames</h3><ul>{review.frame_observations.map((frame, index) => <li key={index}>{Math.floor(frame.timestamp_seconds / 60)}:{String(Math.floor(frame.timestamp_seconds % 60)).padStart(2, '0')} · {frame.observation}</li>)}</ul></>}
          {review.limitations.length > 0 && <p className="field-hint">{review.limitations.join(' ')}</p>}
        </section>
      })()}
      {(video.data.analysis_metadata?.conclusion || video.data.analysis_metadata?.purpose) && <section className="panel section-block conclusion-card">
        <span className="eyebrow">SOURCE-GROUNDED TAKEAWAY</span>
        <h2>Conclusion</h2>
        <p>{video.data.analysis_metadata.conclusion || video.data.analysis_metadata.purpose}</p>
        <small>This summarizes the analyzed material. It does not independently verify claims made in the source.</small>
      </section>}
      <section className="section-block analysis-section">
        <div className="section-heading"><div><span className="eyebrow">ANALYSIS</span><h2>Key details</h2></div></div>
        <div className="analysis-grid">
          {video.data.analysis_metadata?.purpose && <article className="panel analysis-card analysis-card-wide"><h3>Purpose</h3><p>{video.data.analysis_metadata.purpose}</p></article>}
          {(['key_points', 'steps', 'advantages', 'limitations', 'risks', 'topics', 'technologies'] as const).map((key) => {
            const values = video.data?.analysis_metadata?.[key]
            return values?.length ? <article className="panel analysis-card" key={key}><h3>{humanize(key)}</h3><ul>{values.map((value, index) => <li key={`${key}-${index}`}>{value}</li>)}</ul></article> : null
          })}
        </div>
      </section>
      {video.data.transcript && <details className="panel section-block recent-panel">
        <summary>Transcript or source text</summary><p style={{ whiteSpace: 'pre-wrap' }}>{video.data.transcript}</p>
      </details>}
      {video.data.warnings?.length > 0 && <div className="warning-list"><ShieldAlert size={16} /><div>{video.data.warnings.map((warning, index) => <p key={`${warning}-${index}`}>{warning}</p>)}</div></div>}
      <section className="panel section-block processing-checks">
        <div className="section-heading"><h2>Processing checks</h2></div>
        {video.data.processing_steps && Object.keys(video.data.processing_steps).length ? (
          <div className="processing-list">{[
            ...(video.data.processing_steps.page ? [['page', 'Public page retrieval']] : [
              ['download', 'Video download'], ['whisper', 'Whisper audio transcription'],
              ['ocr', 'On-screen OCR'], ['captions', 'Public captions'],
            ]), ['gemini', 'Gemini extraction'],
          ].map(([key, label]) => {
            const state = video.data?.processing_steps?.[key] ?? 'unknown'
            const good = state === 'completed' || state === 'available'
            return <div className="processing-row" key={key}><span>{label}</span><strong className={good ? 'step-good' : 'step-muted'}>{good ? '✓ ' : ''}{humanize(state)}</strong></div>
          })}</div>
        ) : <p className="field-hint">Processing details were not recorded for this older result.</p>}
      </section>
      <section className="section-block"><div className="section-heading"><div><span className="eyebrow">PULLED FROM THIS VIDEO</span><h2>Resources & claims</h2></div><span className="count-pill">{resources.data?.length ?? 0} found</span></div>
        {resources.isLoading ? <Skeleton rows={3} /> : resources.isError ? <ApiError message={apiError(resources.error)} /> : resources.data?.length ? <div className="resource-grid">{resources.data.map((resource) => <ResourceCard resource={resource} key={resource.id} />)}</div> : <EmptyState title="No resources came through." message="The processing job finished without returning extracted resources." />}
      </section>
    </div>
  )
}

export function VaultPage({ verificationOnly = false }: { verificationOnly?: boolean }) {
  const [query, setQuery] = useState('')
  const [keyword, setKeyword] = useState('')
  const [category, setCategory] = useState('')
  const [label, setLabel] = useState(verificationOnly ? 'needs_review' : '')
  const [tag, setTag] = useState('')
  const [collectionId, setCollectionId] = useState('')
  const [minConfidence, setMinConfidence] = useState('')
  const [createdAfter, setCreatedAfter] = useState('')
  const [createdBefore, setCreatedBefore] = useState('')
  const [sort, setSort] = useState('created_at')
  const [descending, setDescending] = useState(true)
  const [page, setPage] = useState(0)
  const limit = 12
  const queryClient = useQueryClient()
  const tags = useQuery({ queryKey: ['tags'], queryFn: async () => (await api.get<string[]>('/tags')).data })
  const collections = useQuery({ queryKey: ['collections'], queryFn: async () => (await api.get<Collection[]>('/collections')).data })
  const result = useQuery({
    queryKey: ['vault', category, label, tag, collectionId, minConfidence, createdAfter, createdBefore, sort, descending, page, keyword],
    queryFn: async () => {
      const params = {
        category: category || undefined, label: label || undefined, tag: tag || undefined,
        collection_id: collectionId || undefined, min_confidence: minConfidence || undefined,
        created_after: createdAfter ? `${createdAfter}T00:00:00Z` : undefined,
        created_before: createdBefore ? `${createdBefore}T23:59:59Z` : undefined,
        sort, descending, limit, offset: page * limit,
      }
      return (await api.get<PageResult>('/vault/resources', { params: { ...params, q: keyword.trim() || undefined } })).data
    },
  })
  const resources = result.data?.results ?? []
  const total = result.data?.total ?? 0
  const runSearch = (event: FormEvent) => { event.preventDefault(); setKeyword(query.trim()); setPage(0) }
  const exportData = async (format: 'json' | 'csv') => {
    try {
      const { data } = await api.get(`/export.${format}`, { responseType: 'blob' })
      const url = URL.createObjectURL(data)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = `vaultiavi-export.${format}`
      anchor.click()
      URL.revokeObjectURL(url)
      toast.success(`${format.toUpperCase()} export downloaded.`)
    } catch (error) { toast.error(apiError(error)) }
  }
  const clearFilters = () => {
    setCategory(''); setLabel(''); setTag(''); setCollectionId(''); setMinConfidence('')
    setCreatedAfter(''); setCreatedBefore(''); setKeyword(''); setQuery(''); setPage(0)
    queryClient.invalidateQueries({ queryKey: ['vault'] })
  }
  return (
    <div className="page-wrap">
      <PageIntro eyebrow="YOUR PERSONAL LIBRARY" title={verificationOnly ? "Verification center" : "The vault"} description="Saved resources, evidence and verification history." action={<div className="button-row"><button className="button button-secondary" onClick={() => void exportData('json')}><Download size={15} /> JSON</button><button className="button button-secondary" onClick={() => void exportData('csv')}><Download size={15} /> CSV</button></div>} />
      <form className="search-bar panel" onSubmit={runSearch}><Search size={18} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search resources, claims, tags…" aria-label="Keyword search" /><button className="button button-primary" type="submit">Search</button>{keyword && <button className="icon-button" type="button" aria-label="Clear search" onClick={() => { setKeyword(''); setQuery('') }}><X size={16} /></button>}</form>
      <div className="vault-tools panel">
        <div className="filter-title"><Filter size={15} /><strong>Filter & sort</strong><button className="text-link subtle" onClick={clearFilters}>Clear all</button></div>
        <div className="filter-grid">
          <label className="field-label compact-field">Category<select value={category} onChange={(e) => { setCategory(e.target.value); setPage(0) }}><option value="">All categories</option>{categories.map((item) => <option key={item} value={item}>{humanize(item)}</option>)}</select></label>
          <label className="field-label compact-field">Verification<select value={label} onChange={(e) => { setLabel(e.target.value); setPage(0) }}><option value="">All labels</option>{statusOptions.map((item) => <option key={item} value={item}>{humanize(item)}</option>)}</select></label>
          <label className="field-label compact-field">Tag<select value={tag} onChange={(e) => { setTag(e.target.value); setPage(0) }}><option value="">Any tag</option>{(tags.data ?? []).map((item) => <option key={item}>{item}</option>)}</select></label>
          <label className="field-label compact-field">Collection<select value={collectionId} onChange={(e) => { setCollectionId(e.target.value); setPage(0) }}><option value="">All collections</option>{(collections.data ?? []).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
          <label className="field-label compact-field">Min. confidence<input aria-label="Minimum confidence" type="number" min="0" max="1" step="0.05" value={minConfidence} onChange={(e) => { setMinConfidence(e.target.value); setPage(0) }} placeholder="0.00–1.00" /></label>
          <label className="field-label compact-field">Added after<input type="date" value={createdAfter} onChange={(e) => { setCreatedAfter(e.target.value); setPage(0) }} /></label>
          <label className="field-label compact-field">Added before<input type="date" value={createdBefore} onChange={(e) => { setCreatedBefore(e.target.value); setPage(0) }} /></label>
          <label className="field-label compact-field">Sort by<select value={sort} onChange={(e) => { setSort(e.target.value); setPage(0) }}><option value="created_at">Date added</option><option value="confidence">Confidence</option><option value="name">Name</option></select></label>
          <button type="button" className="button button-secondary sort-direction" onClick={() => { setDescending((value) => !value); setPage(0) }}>{descending ? <ArrowDown size={14} /> : <ArrowUpRight size={14} />}{descending ? 'Descending' : 'Ascending'}</button>
        </div>
      </div>
      <div className="section-heading vault-results-heading"><div><span className="eyebrow">{keyword ? 'SEARCH RESULTS' : 'YOUR LIBRARY'}</span><h2>{total} {total === 1 ? 'resource' : 'resources'}</h2></div></div>
      {result.isLoading ? <Skeleton rows={4} /> : result.isError ? <ApiError message={apiError(result.error)} /> : resources.length ? <div className="resource-grid">{resources.map((resource) => <ResourceCard resource={resource} key={resource.id} />)}</div> : <EmptyState title={keyword ? 'No matching resources.' : 'Nothing here yet.'} message={keyword ? 'Try another phrase or clear your filters.' : 'Save a video to start building your personal knowledge vault.'} action={!keyword && <Link className="button button-primary" to="/add"><Plus size={15} /> Add a video</Link>} />}
      {total > 0 && <div className="pagination"><span>Showing {page * limit + 1}–{Math.min((page + 1) * limit, total)} of {total}</span><div><button className="icon-button" disabled={page === 0} aria-label="Previous page" onClick={() => setPage((p) => Math.max(0, p - 1))}><ChevronLeft size={18} /></button><span className="page-number">{page + 1}</span><button className="icon-button" disabled={(page + 1) * limit >= total} aria-label="Next page" onClick={() => setPage((p) => p + 1)}><ChevronRight size={18} /></button></div></div>}
    </div>
  )
}

export function ResourcePage() {
  const { id = '' } = useParams()
  const resourceId = Number(id)
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [editing, setEditing] = useState(false)
  const [name, setName] = useState('')
  const [notes, setNotes] = useState('')
  const [sourceUrl, setSourceUrl] = useState('')
  const [claim, setClaim] = useState('')
  const [category, setCategory] = useState('')
  const [tagsText, setTagsText] = useState('')
  const [favorite, setFavorite] = useState(false)
  const [archived, setArchived] = useState(false)
  const detail = useQuery({ queryKey: ['resource', resourceId], queryFn: async () => (await api.get<Resource>(`/resources/${resourceId}`)).data, enabled: Number.isFinite(resourceId) })
  const history = useQuery({ queryKey: ['verification-runs', resourceId], queryFn: async () => (await api.get<VerificationRun[]>(`/resources/${resourceId}/verification-runs`)).data, enabled: Number.isFinite(resourceId) })
  const update = useMutation({
    mutationFn: () => api.patch<Resource>(`/resources/${resourceId}`, {
      name, notes, category,
      ...(sourceUrl.trim() !== (detail.data?.url ?? '') ? { url: sourceUrl.trim() || null } : {}),
      ...(claim.trim() !== (detail.data?.claim ?? '') ? { claim: claim.trim() || null } : {}),
      tags: tagsText.split(',').map((tag) => tag.trim()).filter(Boolean),
      is_favorite: favorite, is_archived: archived,
    }),
    onSuccess: ({ data }) => { queryClient.setQueryData(['resource', resourceId], data); void queryClient.invalidateQueries({ queryKey: ['vault'] }); setEditing(false); toast.success('Resource updated.') },
    onError: (error) => toast.error(apiError(error)),
  })
  const reverify = useMutation({
    mutationFn: () => api.post(`/resources/${resourceId}/reverify`),
    onSuccess: () => { void queryClient.invalidateQueries({ queryKey: ['resource', resourceId] }); void queryClient.invalidateQueries({ queryKey: ['verification-runs', resourceId] }); toast.success('A new verification run was saved.') },
    onError: (error) => toast.error(apiError(error)),
  })
  const confirmSource = useMutation({
    mutationFn: () => api.patch<Resource>('/resources/' + resourceId, { confirm_source: true }),
    onSuccess: () => { void queryClient.invalidateQueries({ queryKey: ['resource', resourceId] }); toast.success('Source confirmed. Re-verify the claim next.') },
    onError: (error) => toast.error(apiError(error)),
  })
  const remove = useMutation({
    mutationFn: () => api.delete(`/resources/${resourceId}`),
    onSuccess: () => { void queryClient.invalidateQueries({ queryKey: ['vault'] }); toast.success('Resource deleted.'); navigate('/vault') },
    onError: (error) => toast.error(apiError(error)),
  })
  const beginEdit = () => {
    if (!detail.data) return
    setName(detail.data.name); setNotes(detail.data.notes ?? '')
    setSourceUrl(detail.data.url ?? ''); setClaim(detail.data.claim ?? '')
    setCategory(detail.data.category ?? 'other'); setTagsText((detail.data.tags ?? []).join(', '))
    setFavorite(!!detail.data.is_favorite); setArchived(!!detail.data.is_archived); setEditing(true)
  }
  if (detail.isLoading) return <PageLoading />
  if (detail.isError || !detail.data) return <ApiError message={apiError(detail.error)} />
  const resource = detail.data
  const evidence = resource.evidence ?? []
  const evidenceGroups = groupEvidence(evidence)
  return (
    <div className="page-wrap">
      <Link to="/vault" className="back-link"><ArrowLeft size={15} /> Back to your vault</Link>
      <div className="detail-header"><div><span className="eyebrow">{humanize(resource.category ?? resource.resource_type)}</span><h1>{resource.name}</h1><p>{resource.description || 'No description was returned for this resource.'}</p></div><div className="detail-actions"><button className="button button-secondary" onClick={beginEdit}><Pencil size={15} /> Edit</button><button className="button button-secondary" disabled={reverify.isPending} onClick={() => reverify.mutate()}>{reverify.isPending ? <LoaderCircle size={15} className="spin" /> : <History size={15} />} Re-verify</button><button className="icon-button danger-icon" aria-label="Delete resource" onClick={() => { if (window.confirm(`Delete “${resource.name}” from your vault?`)) remove.mutate() }}><Trash2 size={16} /></button></div></div>
      <div className="video-meta-row">
        <span className="meta-chip">Extraction: {humanize(resource.extraction_source || 'not recorded')}</span>
        {resource.url && <span className="meta-chip">Link source: {humanize(resource.url_source || 'not recorded')}</span>}
        {resource.url && !['confirmed_discovered', 'confirmed_official'].includes(resource.url_source || '') && <button className="button button-secondary"
          disabled={confirmSource.isPending} onClick={() => confirmSource.mutate()}>
          Confirm this is the official source
        </button>}
        {resource.extraction_confidence != null && <span className="meta-chip">Extraction estimate: {Math.round(resource.extraction_confidence * 100)}%</span>}
        <span className="meta-chip">Timestamp: {resource.timestamp_seconds == null ? 'not recorded' : `${Math.floor(resource.timestamp_seconds / 60)}:${String(Math.floor(resource.timestamp_seconds % 60)).padStart(2, '0')}`}</span>
        <span className="meta-chip">Last checked: {resource.last_checked_at ? new Date(resource.last_checked_at).toLocaleString() : 'not checked'}</span>
      </div>
      {editing && <div className="panel edit-panel"><div className="section-heading"><div><span className="eyebrow">CUSTOMIZE</span><h2>Edit resource</h2></div><button className="icon-button" aria-label="Close edit form" onClick={() => setEditing(false)}><X size={17} /></button></div><form className="edit-grid" onSubmit={(event) => { event.preventDefault(); update.mutate() }}><label className="field-label">Name<input required maxLength={300} value={name} onChange={(e) => setName(e.target.value)} /></label><label className="field-label">Category<select value={category} onChange={(e) => setCategory(e.target.value)}>{categories.map((item) => <option key={item} value={item}>{humanize(item)}</option>)}</select></label><label className="field-label span-two">Source or official URL<input type="url" value={sourceUrl} onChange={(e) => setSourceUrl(e.target.value)} placeholder="https://..." /></label><label className="field-label span-two">Claim to check<textarea maxLength={2000} rows={2} value={claim} onChange={(e) => setClaim(e.target.value)} /></label><label className="field-label span-two">Notes<textarea maxLength={5000} rows={3} value={notes} onChange={(e) => setNotes(e.target.value)} /></label><label className="field-label span-two">Tags <span className="optional">comma separated</span><input value={tagsText} onChange={(e) => setTagsText(e.target.value)} placeholder="python, ai, research" /></label><label className="check-field"><input type="checkbox" checked={favorite} onChange={(e) => setFavorite(e.target.checked)} /> Favorite</label><label className="check-field"><input type="checkbox" checked={archived} onChange={(e) => setArchived(e.target.checked)} /> Archived</label><button className="button button-primary" disabled={update.isPending}>{update.isPending ? 'Saving…' : 'Save changes'}</button></form></div>}
      <div className="detail-grid">
        <section className="panel verification-panel"><div className="verification-main"><StatusBadge status={resource.verification_status} /><ConfidenceBar value={resource.confidence_score} /></div><div className="detail-explanation"><span className="eyebrow">WHAT THE EVIDENCE SAYS</span><p>{resource.claim_explanation || resource.verification_notes || 'The backend did not provide an explanation for this label.'}</p></div><div className="detail-claim"><span className="eyebrow">CLAIM FROM THE VIDEO</span><blockquote>{resource.claim || 'No specific claim was extracted.'}</blockquote>{resource.claim_type && <span className="meta-chip">{humanize(resource.claim_type)} claim</span>}</div>{resource.claim_quote && <div className="quote-box">“{resource.claim_quote}”</div>}</section>
        <aside className="panel detail-side"><span className="eyebrow">RESOURCE DETAILS</span>{resource.url && isSafeLink(resource.url) ? <a className="safe-resource-link" href={resource.url} target="_blank" rel="noopener noreferrer">{resource.url}<ExternalLink size={14} /></a> : <span className="field-hint">No safe external URL was provided.</span>}<div className="detail-property"><span>Source</span><strong>{humanize(resource.url_source || 'not provided')}</strong></div><div className="detail-property"><span>Type</span><strong>{humanize(resource.resource_type)}</strong></div><div className="detail-property"><span>Tags</span><div className="tag-row">{resource.tags.length ? resource.tags.map((tag) => <span className="tag" key={tag}>#{tag}</span>) : <span className="field-hint">None</span>}</div></div><div className="detail-property"><span>Video</span><Link className="text-link" to={`/videos/${resource.video_id}`}>View source video <ArrowUpRight size={13} /></Link></div><div className="detail-property"><span>Saved notes</span><p>{resource.notes || 'No personal notes yet.'}</p></div></aside>
      </div>
      <section className="panel evidence-panel"><div className="section-heading"><div><span className="eyebrow">SOURCE MATERIAL</span><h2>Evidence collected <span className="count-pill">{evidence.length}</span></h2></div></div>{evidence.length ? <div className="evidence-groups">{Object.entries(evidenceGroups).map(([group, entries]) => entries.length > 0 && <div className="evidence-group" key={group}><h3>{group}</h3>{entries.map((item, index) => <article className="evidence-item" key={`${item.source_url}-${index}`}><div className="evidence-meta"><span className="category-chip">{humanize(item.evidence_type || 'source')}</span>{item.source_url && isSafeLink(item.source_url) && <a href={item.source_url} target="_blank" rel="noopener noreferrer" className="text-link">Open source <ExternalLink size={13} /></a>}</div><p>{item.evidence_text || 'No text excerpt was saved.'}</p></article>)}</div>)}</div> : <EmptyState title="No evidence was saved." message="This resource has no source excerpts attached yet." />}<div className="not-available"><MessageCircle size={15} /><span>Community sentiment and sentiment-grouped Reddit/Hacker News items: <strong>not available in backend</strong>.</span></div></section>
      <div className="detail-bottom-grid"><section className="panel"><div className="section-heading"><div><span className="eyebrow">CAUTION FLAGS</span><h2>Scam signals</h2></div></div><div className="not-available"><ShieldAlert size={16} /><span>{resource.scam_signals?.length ? resource.scam_signals.map(humanize).join(" / ") : "No automated caution flags found. This does not establish safety."}</span></div></section><section className="panel"><div className="section-heading"><div><span className="eyebrow">AUDIT TRAIL</span><h2>Verification history</h2></div></div>{history.isLoading ? <Skeleton rows={2} /> : history.isError ? <ApiError message={apiError(history.error)} /> : history.data?.length ? <div className="history-list">{history.data.map((run) => <div className="history-row" key={run.id}><div><StatusBadge status={run.label} /><span className="history-date">{new Date(run.created_at).toLocaleString()}</span></div><strong>{Math.round(run.confidence * 100)}%</strong><p>{run.explanation}</p></div>)}</div> : <EmptyState title="No verification history yet." message="Use Re-verify to add a new evidence snapshot." />}</section></div>
    </div>
  )
}

export function CollectionsPage() {
  const client = useQueryClient()
  const [newName, setNewName] = useState('')
  const [editingId, setEditingId] = useState<number | null>(null)
  const [editName, setEditName] = useState('')
  const [selectedResource, setSelectedResource] = useState<Record<number, string>>({})
  const collections = useQuery({ queryKey: ['collections'], queryFn: async () => (await api.get<Collection[]>('/collections')).data })
  const resources = useQuery({ queryKey: ['all-resources-for-collections'], queryFn: async () => {
    const results: Resource[] = []
    let total = Infinity
    while (results.length < total) {
      const batch = (await api.get<PageResult>('/vault/resources', { params: { limit: 100, offset: results.length } })).data
      total = batch.total
      if (!batch.results.length) break
      results.push(...batch.results)
    }
    return results
  } })
  const refresh = () => { void client.invalidateQueries({ queryKey: ['collections'] }); void client.invalidateQueries({ queryKey: ['vault'] }) }
  const create = useMutation({ mutationFn: () => api.post('/collections', { name: newName }), onSuccess: () => { setNewName(''); refresh(); toast.success('Collection created.') }, onError: (error) => toast.error(apiError(error)) })
  const rename = useMutation({ mutationFn: (id: number) => api.patch(`/collections/${id}`, { name: editName }), onSuccess: () => { setEditingId(null); refresh(); toast.success('Collection renamed.') }, onError: (error) => toast.error(apiError(error)) })
  const remove = useMutation({ mutationFn: (id: number) => api.delete(`/collections/${id}`), onSuccess: refresh, onError: (error) => toast.error(apiError(error)) })
  const add = useMutation({ mutationFn: ({ collectionId, resourceId }: { collectionId: number; resourceId: number }) => api.post(`/collections/${collectionId}/resources/${resourceId}`), onSuccess: refresh, onError: (error) => toast.error(apiError(error)) })
  const detach = useMutation({ mutationFn: ({ collectionId, resourceId }: { collectionId: number; resourceId: number }) => api.delete(`/collections/${collectionId}/resources/${resourceId}`), onSuccess: refresh, onError: (error) => toast.error(apiError(error)) })
  return (
    <div className="page-wrap">
      <PageIntro eyebrow="ORGANIZE YOUR LEARNING" title="Collections" description="Group saved resources around a topic, course, or project." />
      <form className="create-collection panel" onSubmit={(event) => { event.preventDefault(); if (newName.trim()) create.mutate() }}><div className="create-icon"><Plus size={19} /></div><div><strong>Start a new collection</strong><span>Give your saved discoveries a place to live.</span></div><input aria-label="Collection name" required maxLength={100} value={newName} onChange={(e) => setNewName(e.target.value)} placeholder="e.g. Agentic AI research" /><button className="button button-primary" disabled={create.isPending}>Create</button></form>
      {collections.isLoading ? <Skeleton rows={3} /> : collections.isError ? <ApiError message={apiError(collections.error)} /> : collections.data?.length ? <div className="collection-list">{collections.data.map((collection) => <article className="panel collection-card" key={collection.id}><div className="collection-heading"><div className="collection-mark"><span>{collection.name.slice(0, 1).toUpperCase()}</span></div><div className="collection-name">{editingId === collection.id ? <form onSubmit={(event) => { event.preventDefault(); rename.mutate(collection.id) }}><input aria-label="New collection name" value={editName} onChange={(e) => setEditName(e.target.value)} /><button className="icon-button" aria-label="Save name"><Check size={16} /></button></form> : <><h2>{collection.name}</h2><span>{collection.resource_ids.length} saved {collection.resource_ids.length === 1 ? 'resource' : 'resources'}</span></>}</div><div className="collection-actions">{editingId !== collection.id && <button className="icon-button" title="Rename collection" aria-label={`Rename ${collection.name}`} onClick={() => { setEditingId(collection.id); setEditName(collection.name) }}><Pencil size={15} /></button>}<button className="icon-button danger-icon" aria-label={`Delete ${collection.name}`} onClick={() => { if (window.confirm(`Delete the “${collection.name}” collection? Resources won’t be deleted.`)) remove.mutate(collection.id) }}><Trash2 size={15} /></button></div></div><div className="collection-resources">{collection.resource_ids.length ? collection.resource_ids.map((id) => { const resource = resources.data?.find((item) => item.id === id); return <div className="collection-resource" key={id}><Link to={`/resources/${id}`}>{resource?.name ?? `Resource #${id}`}</Link><button className="icon-button" aria-label={`Remove ${resource?.name ?? 'resource'} from collection`} onClick={() => detach.mutate({ collectionId: collection.id, resourceId: id })}><X size={14} /></button></div> }) : <p className="field-hint">No resources in this collection yet.</p>}</div><div className="collection-add-row"><select aria-label={`Choose a resource for ${collection.name}`} value={selectedResource[collection.id] ?? ''} onChange={(e) => setSelectedResource((state) => ({ ...state, [collection.id]: e.target.value }))}><option value="">Add an existing resource…</option>{(resources.data ?? []).filter((item) => !collection.resource_ids.includes(item.id)).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select><button className="button button-secondary" disabled={!selectedResource[collection.id] || add.isPending} onClick={() => add.mutate({ collectionId: collection.id, resourceId: Number(selectedResource[collection.id]) })}><Plus size={14} /> Add</button></div></article>)}</div> : <EmptyState title="No collections yet." message="Create one above to keep related resources together." />}
    </div>
  )
}

export function AskPage() {
  const [question, setQuestion] = useState('')
  const [platform, setPlatform] = useState('')
  const [after, setAfter] = useState('')

  const [hasAsked, setHasAsked] = useState(false)
  const ask = useMutation({
    mutationFn: async (prompt: string) => (await api.post<AskResponse>('/search/ask', {
      question: prompt, top_k: 5, platform: platform || undefined,
      created_after: after ? new Date(after).toISOString() : undefined,
    })).data,
    onError: (error) => toast.error(apiError(error)),
  })
  const submit = (event: FormEvent) => { event.preventDefault(); if (question.trim()) { setHasAsked(true); ask.mutate(question.trim()) } }
  return (
    <div className="page-wrap ask-wrap">
      <PageIntro eyebrow="GROUNDED IN YOUR SAVED SOURCES" title="Ask your vault." description="Remember a tool, repo, or idea from a video? Ask in your own words." />
      <div className="panel form-stack">
        <label className="field-label">Filter by platform<select value={platform} onChange={(e) => setPlatform(e.target.value)}>
          <option value="">All platforms</option>
          {['youtube', 'instagram', 'github', 'website', 'upload'].map(p => <option key={p}>{p}</option>)}
        </select></label>
        <label className="field-label">Saved after<input type="date" value={after} onChange={(e) => setAfter(e.target.value)} /></label>
      </div>
      <form className="ask-box panel" onSubmit={submit}><div className="ask-spark"><Sparkles size={20} /></div><label className="sr-only" htmlFor="question">Ask your vault</label><textarea id="question" rows={3} maxLength={1000} value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="That free Gemini repo I saw…" /><div className="ask-footer"><button className="button button-primary" disabled={ask.isPending || question.trim().length < 3}>{ask.isPending ? <><LoaderCircle size={15} className="spin" /> Searching…</> : <>Ask my vault <ArrowRight size={15} /></>}</button></div></form>
      {ask.isError && <div role="alert" className="inline-error ask-error">{apiError(ask.error)}{apiError(ask.error).includes('not configured') && <span>Ask is unavailable until the backend has a Gemini key and RAG_API_KEY.</span>}</div>}
      {ask.isPending && <div className="ask-loading"><Skeleton rows={3} /><span>Searching your saved transcripts and evidence…</span></div>}
      {ask.data && <div className="ask-results"><div className="answer-card panel"><div className="answer-label"><Sparkles size={16} /><span>GROUNDED ANSWER</span></div><p>{ask.data.answer}</p>{ask.data.sources?.length > 0 && <div className="citation-row">{ask.data.sources.map((source) => <span className="citation-chip" key={source.id}>{source.id} · {humanize(source.source_type)}</span>)}</div>}</div><div className="section-heading"><div><span className="eyebrow">FROM YOUR LIBRARY</span><h2>Best matches</h2></div><span className="count-pill">{ask.data.top_videos?.length ?? 0} videos</span></div>{ask.data.top_videos?.length ? <div className="ask-video-grid">{ask.data.top_videos.slice(0, 3).map((video) => <article className="panel ask-video-card" key={video.video_id}><AuthThumbnail path={video.thumbnail_url} videoId={video.video_id} /><div className="ask-video-copy"><span className="eyebrow">{video.platform || "Content"} #{video.video_id}</span><h3><Link to={`/videos/${video.video_id}`}>{video.title || `Saved video ${video.video_id}`}</Link></h3><p>{video.summary || 'No summary saved.'}</p>{video.url && isSafeLink(video.url) && <a href={video.url} target="_blank" rel="noopener noreferrer">Original source <ExternalLink size={13} /></a>}{video.matching_resources?.length > 0 && <div className="matching-resources">{video.matching_resources.map((item) => <Link to={`/resources/${item.id}`} key={item.id}><span>{item.name}</span><StatusBadge status={item.label} />{item.confidence != null && <small>{Math.round(item.confidence * 100)}%</small>}</Link>)}</div>}<div className="match-reason"><Lightbulb size={14} /><span>{video.reason}</span></div></div></article>)}</div> : <EmptyState title="Nothing relevant found." message="Your vault didn’t return a matching video. Try a different phrase, or save more learning material first." />}</div>}
      {!hasAsked && <div className="ask-prompts"><span>TRY ASKING</span>{['Which tools did I save for AI agents?', 'Find that free Gemini repo', 'What did I learn about vector search?'].map((prompt) => <button className="prompt-chip" key={prompt} onClick={() => setQuestion(prompt)}>{prompt}<ArrowUpRight size={13} /></button>)}</div>}
    </div>
  )
}

function AuthThumbnail({ videoId }: { videoId: number; path?: string | null }) {
  const [objectUrl, setObjectUrl] = useState<string | null>(null)
  const target = `/videos/${videoId}/thumbnail`
  useEffect(() => {
    let active = true
    let url = ''
    api.get(target, { responseType: 'blob' }).then(({ data }) => {
      url = URL.createObjectURL(data)
      if (active) setObjectUrl(url)
      else URL.revokeObjectURL(url)
    }).catch(() => { if (active) setObjectUrl(null) })
    return () => { active = false; if (url) URL.revokeObjectURL(url) }
  }, [target])
  return <div className="ask-thumb">{objectUrl ? <img src={objectUrl} alt="" /> : <div className="thumb-placeholder"><VideoIcon size={25} /></div>}</div>
}

function PageIntro({ eyebrow, title, description, action }: { eyebrow: string; title: string; description: string; action?: React.ReactNode }) {
  return <div className="page-intro"><div><span className="eyebrow">{eyebrow}</span><h1>{title}</h1><p>{description}</p></div>{action && <div className="intro-action">{action}</div>}</div>
}

function PageLoading() { return <div className="page-wrap"><div className="skeleton-line short" /><div className="skeleton-line medium" /><Skeleton rows={4} /></div> }

function ApiError({ message }: { message: string }) {
  return <div className="api-error" role="alert"><FileQuestion size={18} /><div><strong>Couldn’t load this from the backend.</strong><p>{message}</p></div></div>
}

function groupEvidence(items: Evidence[]) {
  const grouped: Record<string, Evidence[]> = { 'Official sources': [], 'GitHub evidence': [], 'Other saved evidence': [] }
  for (const item of items) {
    const type = (item.evidence_type ?? '').toLowerCase()
    if (type.includes('github')) grouped['GitHub evidence'].push(item)
    else if (['official', 'page', 'pricing_page', 'terms'].some((known) => type.includes(known))) grouped['Official sources'].push(item)
    else grouped['Other saved evidence'].push(item)
  }
  return grouped
}

function humanize(value: string) { return value.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase()) }
