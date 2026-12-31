import { useEffect, useState, type ChangeEvent, type FormEvent } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { toast } from 'sonner'
import { AlertCircle, CheckCircle2, Clapperboard, Film, FileUp, Link2, LoaderCircle, UploadCloud } from 'lucide-react'
import { api, apiError, type Collection } from '../api'
import { contentPlatform } from '../contentPlatform'

interface Job {
  job_id: number
  status: 'queued' | 'running' | 'completed' | 'failed'
  current_step: string
  percent: number
  video_id: number | null
  error: string | null
}

const MAX_UPLOAD_BYTES = 100 * 1024 * 1024
const ACCEPTED_TYPES: Record<string, string> = {
  'video/mp4': '.mp4',
  'video/quicktime': '.mov',
  'video/webm': '.webm',
}

export function AddVideoPage() {
  const [params] = useSearchParams()
  const [tab, setTab] = useState<'link' | 'upload'>('link')
  const [url, setUrl] = useState(params.get('url') ?? '')
  const [language, setLanguage] = useState('en')
  const [analyzeVisuals, setAnalyzeVisuals] = useState(true)
  const [customName, setCustomName] = useState('')
  const [collectionId, setCollectionId] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [uploadPercent, setUploadPercent] = useState(0)
  const [jobId, setJobId] = useState<number | null>(null)
  const [submitError, setSubmitError] = useState('')
  const navigate = useNavigate()
  const collections = useQuery({ queryKey: ['collections'], queryFn: async () => (await api.get<Collection[]>('/collections')).data })
  const job = useQuery({
    queryKey: ['job', jobId],
    queryFn: async () => (await api.get<Job>(`/jobs/${jobId}`)).data,
    enabled: jobId != null,
    refetchInterval: (query) => {
      const current = query.state.data as Job | undefined
      return current && ['completed', 'failed'].includes(current.status) ? false : 2000
    },
  })

  useEffect(() => {
    if (job.data?.status === 'completed' && job.data.video_id) navigate(`/videos/${job.data.video_id}`)
  }, [job.data?.status, job.data?.video_id, navigate])
  const mutation = useMutation({
    mutationFn: async () => {
      setSubmitError('')
      setJobId(null)
      setUploadPercent(0)
      let response
      if (tab === 'link') {
        if (!/^https?:\/\//i.test(url.trim()) || !contentPlatform(url.trim())) {
          throw new Error('Paste a public HTTP or HTTPS URL.')
        }
        response = await api.post('/content/analyze', {
          url: url.trim(),
          language,
          analyze_visuals: analyzeVisuals,
          custom_name: customName || null,
          save_to_collection: collectionId ? Number(collectionId) : null,
        })
      } else {
        if (!file) throw new Error('Choose a video file first.')
        if (!validVideoFile(file)) throw new Error('Choose an MP4, MOV, or WebM file with a matching file type.')
        if (file.size > MAX_UPLOAD_BYTES) throw new Error('The maximum upload size is 100 MB.')
        const form = new FormData()
        const extension = file.name.toLowerCase().split('.').pop()
        const mime = Object.entries(ACCEPTED_TYPES).find(([, ext]) => ext === `.${extension}`)?.[0]
        form.append('file', file.type ? file : new File([file], file.name, { type: mime }))
        response = await api.post('/videos/upload', form, {
          params: { custom_name: customName || undefined, save_to_collection: collectionId || undefined },
          onUploadProgress: (progress) => setUploadPercent(progress.total ? Math.round((progress.loaded * 100) / progress.total) : 0),
        })
      }
      return response.data as { job_id: number; duplicate: boolean }
    },
    onSuccess: (result) => {
      setJobId(result.job_id)
      if (result.duplicate) toast.success('This video is already in your vault.')
      else toast.success('Video received. Processing has started.')
    },
    onError: (error) => {
      const message = apiError(error)
      setSubmitError(message)
      toast.error(message)
    },
  })

  const selectFile = (event: ChangeEvent<HTMLInputElement>) => {
    const selected = event.target.files?.[0] ?? null
    setFile(selected)
    setSubmitError('')
    if (!selected) return
    if (!validVideoFile(selected)) setSubmitError('That file type is not supported. Choose MP4, MOV, or WebM.')
    else if (selected.size > MAX_UPLOAD_BYTES) setSubmitError('The maximum upload size is 100 MB.')
  }
  const submit = (event: FormEvent) => {
    event.preventDefault()
    mutation.mutate()
  }
  const currentJob = job.data
  const processing = currentJob && ['queued', 'running'].includes(currentJob.status)

  return (
    <div className="page-wrap">
      <PageIntro eyebrow="ADD TO YOUR LIBRARY" title="Analyze content" description="Analyze a public URL or upload a video to extract resources and check claims." />
      <div className="add-layout">
        <section className="panel add-panel">
          <div className="tab-switch">
            <button className={tab === 'upload' ? 'tab active' : 'tab'} onClick={() => { setTab('upload'); setSubmitError('') }}><FileUp size={16} /> Upload a file</button>
            <button className={tab === 'link' ? 'tab active' : 'tab'} onClick={() => { setTab('link'); setSubmitError('') }}><Link2 size={16} /> Content URL</button>
          </div>
          <form onSubmit={submit} className="form-stack">
            {tab === 'link' ? (
              <label className="field-label">Public content URL
                <input type="url" required value={url} onChange={(event) => setUrl(event.target.value)} placeholder="https://…" />
                <span className="field-hint">{contentPlatform(url) || 'YouTube, Instagram, GitHub, articles and public websites.'}</span>
              </label>
            ) : (
              <div className="field-label">Video file
                <label className={`upload-drop ${file ? 'has-file' : ''}`}>
                  <input aria-label="Choose a video file" type="file" accept=".mp4,.mov,.webm,video/mp4,video/quicktime,video/webm" onChange={selectFile} />
                  {file ? <><Film size={25} /><strong>{file.name}</strong><span>{(file.size / 1024 / 1024).toFixed(1)} MB · click to change</span></> : <><UploadCloud size={28} /><strong>Choose a video</strong><span>MP4, MOV, or WebM · up to 100 MB</span></>}
                </label>
                {uploadPercent > 0 && uploadPercent < 100 && <div className="progress-wrap"><div className="progress-track"><span style={{ width: `${uploadPercent}%` }} /></div><span>{uploadPercent}% uploaded</span></div>}
              </div>
            )}
            {tab === 'link' && (!url || ['YouTube', 'Instagram Reel'].includes(contentPlatform(url))) && <>
              <label className="field-label">Caption language<input value={language} required pattern="[a-zA-Z]{2,3}(-[a-zA-Z]{2,4})?" maxLength={10} onChange={(event) => setLanguage(event.target.value)} /></label>
              <label className="check-field"><input type="checkbox" checked={analyzeVisuals} onChange={(event) => setAnalyzeVisuals(event.target.checked)} /> Compare video frames, audio and captions</label>
              <span className="field-hint">VaultAvi tries to inspect the actual video and cover. If the platform blocks access, it can fall back to public captions and will show what was skipped.</span>
            </>}
            <label className="field-label">Give it a name <span className="optional">(optional)</span>
              <input maxLength={200} value={customName} onChange={(event) => setCustomName(event.target.value)} placeholder="e.g. Gemini agents tutorial" />
            </label>
            <label className="field-label">Add to a collection <span className="optional">(optional)</span>
              <select value={collectionId} onChange={(event) => setCollectionId(event.target.value)}>
                <option value="">No collection</option>
                {(collections.data ?? []).map((collection) => <option value={collection.id} key={collection.id}>{collection.name}</option>)}
              </select>
            </label>
            {submitError && <div role="alert" className="inline-error"><AlertCircle size={16} />{submitError}</div>}
            {submitError && tab === 'link' && <span className="field-hint">For blocked videos, try uploading a file you are authorized to use.</span>}
            <button className="button button-primary button-wide" disabled={mutation.isPending || !!processing || (tab === 'upload' && !!file && !!submitError)}>
              {mutation.isPending ? <><span className="spinner small" /> Sending…</> : <>{tab === 'upload' ? 'Upload and analyze' : 'Save and analyze'} <Clapperboard size={16} /></>}
            </button>
          </form>
          {processing && currentJob && (
            <div className="job-progress" aria-live="polite">
              <div className="job-heading"><div><span className="eyebrow">PROCESSING VIDEO</span><strong>{friendlyStep(currentJob.current_step)}</strong></div><span>{currentJob.percent}%</span></div>
              <div className="progress-track"><span style={{ width: `${currentJob.percent}%` }} /></div>
              <div className="job-step"><LoaderCircle size={14} className="spin" /> {friendlyStep(currentJob.current_step)} · updating every 2 seconds</div>
            </div>
          )}
          {currentJob?.status === 'failed' && <div className="job-failed"><AlertCircle size={17} /><div><strong>We couldn’t finish this video.</strong><p>{currentJob.error || 'The backend did not include an error message.'}</p>{tab === 'link' && <span>If the link is private or blocked, try uploading a downloaded copy.</span>}</div></div>}
          {job.isError && <div role="alert" className="inline-error">{apiError(job.error)}</div>}
        </section>
        <aside className="add-aside">
          <div className="info-card verification-info"><span className="info-icon"><CheckCircle2 size={18} /></span><div><h3>How verification works</h3><p>A reachable link is <strong>not</strong> a verified claim. The verified label needs supporting evidence with an exact quote. Community comments can only lower confidence.</p></div></div>
          <div className="info-card"><span className="info-icon muted"><ShieldCheckIcon /></span><div><h3>Your videos stay private</h3><p>Uploads and saved resources belong to your account. Temporary source files are removed after processing.</p></div></div>
          <div className="supported-note"><span>SUPPORTED SOURCES</span><div><i className="source-dot yt" /> YouTube</div><div><i className="source-dot ig" /> Instagram Reels</div><small>Reels support depends on public availability.</small></div>
        </aside>
      </div>
    </div>
  )
}

function validVideoFile(file: File) {
  const extension = `.${file.name.toLowerCase().split('.').pop()}`
  return Object.entries(ACCEPTED_TYPES).some(([type, ext]) => ext === extension && (!file.type || file.type === type))
}

function PageIntro({ eyebrow, title, description }: { eyebrow: string; title: string; description: string }) {
  return <div className="page-intro"><span className="eyebrow">{eyebrow}</span><h1>{title}</h1><p>{description}</p></div>
}

function friendlyStep(step: string) {
  return step.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase())
}

function ShieldCheckIcon() {
  return <span aria-hidden="true">⌑</span>
}
