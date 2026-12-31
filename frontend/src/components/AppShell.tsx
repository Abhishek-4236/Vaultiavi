import { useEffect, useState } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import axios from 'axios'
import { toast } from 'sonner'
import {
  Archive, ArrowUpRight, BookOpen, CircleHelp, FlaskConical, LayoutDashboard,
  Library, LogOut, Menu, Moon, Plus, Search, Sun, X, ShieldCheck, Settings,
} from 'lucide-react'
import { api, apiError } from '../api'
import { authStore, useAuth } from '../store'

const links = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/add', label: 'Analyze content', icon: Plus },
  { to: '/library', label: 'Knowledge library', icon: Archive },
  { to: '/collections', label: 'Collections', icon: Library },
  { to: '/ask', label: 'AI search', icon: Search },
  { to: '/verification', label: 'Verification center', icon: ShieldCheck },
  { to: '/settings', label: 'Settings', icon: Settings },
  { to: '/tools', label: 'API tools', icon: FlaskConical },
]
const apiRoot = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api/v1').replace(/\/api\/v1\/?$/, '')

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user } = useAuth()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const health = useQuery({
    queryKey: ['api-health'],
    queryFn: async () => (await axios.get<{ status: string }>(`${apiRoot}/health`, { timeout: 5000 })).data,
    refetchInterval: 30_000,
  })
  const [menuOpen, setMenuOpen] = useState(false)
  const [dark, setDark] = useState(() => localStorage.getItem('vaultiavi.theme') === 'dark')
  useEffect(() => {
    const sync = () => setDark(localStorage.getItem('vaultiavi.theme') === 'dark')
    window.addEventListener('vaultiavi:theme', sync)
    return () => window.removeEventListener('vaultiavi:theme', sync)
  }, [])
  const toggleTheme = () => {
    const next = !dark
    setDark(next)
    localStorage.setItem('vaultiavi.theme', next ? 'dark' : 'light')
    document.documentElement.dataset.theme = next ? 'dark' : 'light'
  }
  const logout = async () => {
    const token = sessionStorage.getItem('vaultiavi.refresh')
    try {
      if (token) await api.post('/auth/logout', { refresh_token: token })
    } catch (error) {
      toast.error(apiError(error))
    } finally {
      authStore.getState().clear()
      queryClient.clear()
      navigate('/login', { replace: true })
      toast.success('You’re signed out.')
    }
  }
  return (
    <div className="app-root" data-theme={dark ? 'dark' : 'light'}>
      <header className="mobile-header">
        <button className="icon-button mobile-menu" aria-label="Open navigation" onClick={() => setMenuOpen((open) => !open)}>
          {menuOpen ? <X size={20} /> : <Menu size={20} />}
        </button>
        <Brand />
        <button className="icon-button" aria-label="Toggle color theme" onClick={toggleTheme}>{dark ? <Sun size={18} /> : <Moon size={18} />}</button>
      </header>
      {menuOpen && <button className="mobile-scrim" aria-label="Close navigation" onClick={() => setMenuOpen(false)} />}
      <aside className={`sidebar ${menuOpen ? 'sidebar-open' : ''}`}>
        <Brand />
        <div className="workspace-pill"><span className="workspace-dot" /> PERSONAL VAULT</div>
        <div className="nav-caption">WORKSPACE</div>
        <nav className="nav-list" aria-label="Main navigation">
          {links.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} onClick={() => setMenuOpen(false)} className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
              <Icon size={17} strokeWidth={1.8} /><span>{label}</span>
              {to === '/ask' && <span className="nav-new">AI</span>}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-tip">
            <div className="tip-icon"><CircleHelp size={17} /></div>
            <strong>Source verification</strong>
            <span>Review available evidence for your saved claims.</span>
            <NavLink to="/dashboard#verification-guide">How it works <ArrowUpRight size={13} /></NavLink>
          </div>
          <div className="user-strip">
            <div className="avatar">{(user?.email?.[0] ?? 'V').toUpperCase()}</div>
            <div className="user-copy"><strong>{user?.email ?? 'Your account'}</strong><span>Personal workspace</span></div>
            <button className="icon-button logout-button" title="Sign out" aria-label="Sign out" onClick={logout}><LogOut size={16} /></button>
          </div>
        </div>
      </aside>
      <main className="main-column">
        <div className="topbar">
          <div className="breadcrumb"><BookOpen size={15} /><span>VaultAvi</span><span className="crumb-slash">/</span><span className="crumb-muted">Personal knowledge</span></div>
          <div className="topbar-actions"><span className={`api-indicator ${health.isError ? 'api-offline' : ''}`}><i /> {health.isLoading ? 'Checking API' : health.isError ? 'API unavailable' : 'API connected'}</span><button className="icon-button" aria-label="Toggle color theme" onClick={toggleTheme}>{dark ? <Sun size={18} /> : <Moon size={18} />}</button></div>
        </div>
        <div className="page-content">{children}</div>
      </main>
    </div>
  )
}

function Brand() {
  return (
    <div className="brand">
      <div className="brand-mark"><span /><span /><span /></div>
      <span>vault<span className="brand-light">avi</span></span>
    </div>
  )
}
