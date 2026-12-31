import { useState, type FormEvent } from 'react'
import { useMutation } from '@tanstack/react-query'
import { api, apiError } from '../api'

type Tool = 'transcript' | 'extract' | 'verify' | 'verify-claim' | 'check-url' | 'process' | 'index'

const tools: { value: Tool; label: string }[] = [
  { value: 'transcript', label: 'Get YouTube transcript' },
  { value: 'extract', label: 'Extract resources from YouTube' },
  { value: 'verify', label: 'Verify YouTube resources' },
  { value: 'verify-claim', label: 'Verify a claim against a URL' },
  { value: 'check-url', label: 'Check a URL' },
  { value: 'process', label: 'Process and save a YouTube video' },
  { value: 'index', label: 'Index the vault for Ask' },
]

export function ApiToolsPage() {
  const [tool, setTool] = useState<Tool>('check-url')
  const [url, setUrl] = useState('')
  const [language, setLanguage] = useState('en')
  const [claim, setClaim] = useState('')
  const [key, setKey] = useState('')
  const [force, setForce] = useState(false)
  const youtube = ['transcript', 'extract', 'verify', 'process'].includes(tool)
  const run = useMutation({
    mutationFn: async () => {
      if (tool === 'index') {
        return (await api.post('/knowledge/index', null, { params: { force }, headers: { 'X-Vault-API-Key': key }, timeout: 180_000 })).data
      }
      const body = youtube ? { youtube_url: url, language }
        : tool === 'verify-claim' ? { url, claim } : { url }
      return (await api.post(`/videos/${tool}`, body, { timeout: 180_000 })).data
    },
  })
  const submit = (event: FormEvent) => { event.preventDefault(); run.mutate() }
  return <div className="page-wrap">
    <div className="page-intro"><div><span className="eyebrow">BACKEND DIAGNOSTICS</span><h1>API tools</h1><p>Run the individual video and indexing operations exposed by the backend.</p></div></div>
    <section className="panel add-panel">
      <form className="form-stack" onSubmit={submit}>
        <label className="field-label">Operation<select value={tool} onChange={(event) => { setTool(event.target.value as Tool); run.reset() }}>{tools.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}</select></label>
        {tool !== 'index' && <label className="field-label">{youtube ? 'YouTube URL' : 'Source URL'}<input type="url" required value={url} onChange={(event) => setUrl(event.target.value)} /></label>}
        {youtube && <label className="field-label">Language<input required value={language} onChange={(event) => setLanguage(event.target.value)} /></label>}
        {tool === 'verify-claim' && <label className="field-label">Claim<textarea required value={claim} onChange={(event) => setClaim(event.target.value)} /></label>}
        {tool === 'index' && <><label className="field-label">RAG key<input type="password" required autoComplete="off" value={key} onChange={(event) => setKey(event.target.value)} /></label><label className="check-field"><input type="checkbox" checked={force} onChange={(event) => setForce(event.target.checked)} /> Force rebuild</label></>}
        {tool === 'process' && <p className="field-hint">This operation saves a video and its resources to your vault.</p>}
        {run.isError && <div role="alert" className="inline-error">{apiError(run.error)}</div>}
        <button className="button button-primary" disabled={run.isPending}>{run.isPending ? 'Running…' : 'Run operation'}</button>
      </form>
      {run.isSuccess && <div className="section-block"><h2>Response</h2><pre className="api-response">{JSON.stringify(run.data, null, 2)}</pre></div>}
    </section>
  </div>
}
