import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { api, apiError, type Video } from '../api'
import { useAuth } from '../store'

export function LibraryPage() {
  const [q, setQ] = useState('')
  const [platform, setPlatform] = useState('')
  const [category, setCategory] = useState('')
  const [offset, setOffset] = useState(0)
  const query = useQuery({
    queryKey: ['content-library', q, platform, category, offset],
    queryFn: async () => (await api.get<{ total: number; results: Video[] }>('/videos', {
      params: { q: q || undefined, platform: platform || undefined, category: category || undefined, offset, limit: 20 },
    })).data,
  })
  return <div className="page-wrap">
    <div className="section-heading"><div><span className="eyebrow">PERSONAL LIBRARY</span><h1>Knowledge library</h1></div>
      <Link className="button button-primary" to="/add">Analyze content</Link></div>
    <div className="panel form-stack">
      <label className="field-label">Search content<input value={q} onChange={(e) => { setQ(e.target.value); setOffset(0) }} /></label>
      <label className="field-label">Platform<select value={platform} onChange={(e) => { setPlatform(e.target.value); setOffset(0) }}>
        <option value="">All platforms</option>{['youtube', 'instagram', 'github', 'website', 'upload'].map(p => <option key={p}>{p}</option>)}
      </select></label>
      <label className="field-label">Content type<select value={category} onChange={(e) => { setCategory(e.target.value); setOffset(0) }}>
        <option value="">All types</option>{['tutorial', 'demo', 'promotion', 'article', 'repository', 'internship', 'competition', 'product', 'commentary', 'other'].map(c => <option key={c}>{c}</option>)}
      </select></label>
    </div>
    {query.isLoading ? <p>Loading library…</p> : query.isError ? <p role="alert">{apiError(query.error)}</p> :
      query.data?.results.length ? <div className="resource-grid">{query.data.results.map(item =>
        <article className="panel resource-card" key={item.video_id}>
          <span className="category-chip">{item.platform}</span>
          <h2><Link to={'/videos/' + item.video_id}>{item.title || 'Saved content'}</Link></h2>
          <p>{item.summary}</p>
        </article>)}</div> : <p>No matching content.</p>}
    <div className="button-row"><button className="button button-secondary" disabled={!offset} onClick={() => setOffset(Math.max(0, offset - 20))}>Previous</button>
      <button className="button button-secondary" disabled={offset + 20 >= (query.data?.total ?? 0)} onClick={() => setOffset(offset + 20)}>Next</button></div>
  </div>
}

export function SettingsPage() {
  const { user } = useAuth()
  const [theme, setTheme] = useState(() => localStorage.getItem('vaultiavi.theme') || 'light')
  const changeTheme = (value: string) => {
    setTheme(value)
    localStorage.setItem('vaultiavi.theme', value)
    document.documentElement.dataset.theme = value
    window.dispatchEvent(new CustomEvent('vaultiavi:theme', { detail: value }))
  }
  return <div className="page-wrap"><h1>Settings</h1><section className="panel form-stack">
    <h2>Account</h2><p>{user?.email || 'Signed in'}</p>
    <label className="field-label">Appearance<select value={theme} onChange={(e) => changeTheme(e.target.value)}>
      <option value="light">Light</option><option value="dark">Dark</option>
    </select></label>
  </section></div>
}
