import { useEffect } from 'react'
import { BrowserRouter, Navigate, Outlet, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Toaster } from 'sonner'
import { AppShell } from './components/AppShell'
import { ErrorBoundary } from './components/ErrorBoundary'
import { AuthPage } from './pages/AuthPage'
import { AskPage, CollectionsPage, ResourcePage, VideoPage, VaultPage } from './pages/VaultPages'
import { DashboardPage } from './pages/DashboardPage'
import { AddVideoPage } from './pages/AddVideoPage'
import { LibraryPage, SettingsPage } from './pages/LibraryPages'
import { ApiToolsPage } from './pages/ApiToolsPage'
import { authStore } from './store'
import { api } from './api'
import { useAuth } from './store'
import './App.css'
import './readability.css'

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false, staleTime: 15_000 } },
})

// Refresh tokens rotate. Share the initial refresh across React's development mounts.
let bootstrapSession: Promise<void> | undefined
const initialRefreshToken = sessionStorage.getItem('vaultiavi.refresh')

function AuthBootstrap() {
  const navigate = useNavigate()
  const setSession = authStore((state) => state.setSession)
  const setReady = authStore((state) => state.setReady)
  useEffect(() => {
    const refreshToken = initialRefreshToken
    if (!refreshToken) {
      setReady(true)
      return
    }
    bootstrapSession ??= api.post('/auth/refresh', { refresh_token: refreshToken })
      .then(async ({ data }) => {
        setSession(data.access_token, data.refresh_token)
        const account = await api.get('/auth/me')
        authStore.getState().setUser(account.data)
      })
      .catch(() => { authStore.getState().clear(); navigate('/login', { replace: true }) })
      .finally(() => { setReady(true) })
  }, [navigate, setReady, setSession])
  return null
}

function RequireAuth() {
  const { accessToken, ready } = useAuth()
  const location = useLocation()
  if (!ready) return <div className="boot-screen"><div className="spinner" /><span>Opening your vault…</span></div>
  if (!accessToken) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  return <AppShell><Outlet /></AppShell>
}

function AppRoutes() {
  const { accessToken } = useAuth()
  useEffect(() => {
    const clearCache = () => queryClient.clear()
    window.addEventListener('vaultiavi:logged-out', clearCache)
    return () => window.removeEventListener('vaultiavi:logged-out', clearCache)
  }, [])
  return (
    <>
      <AuthBootstrap />
      <Routes>
        <Route path="/login" element={accessToken ? <Navigate to="/dashboard" replace /> : <AuthPage mode="login" />} />
        <Route path="/register" element={accessToken ? <Navigate to="/dashboard" replace /> : <AuthPage mode="register" />} />
        <Route element={<RequireAuth />}>
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/add" element={<AddVideoPage />} />
          <Route path="/videos/:id" element={<VideoPage />} />
          <Route path="/vault" element={<VaultPage key="vault" />} />
          <Route path="/library" element={<LibraryPage />} />
          <Route path="/verification" element={<VaultPage key="verification" verificationOnly />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/resources/:id" element={<ResourcePage />} />
          <Route path="/collections" element={<CollectionsPage />} />
          <Route path="/ask" element={<AskPage />} />
          <Route path="/tools" element={<ApiToolsPage />} />
        </Route>
        <Route path="*" element={<Navigate to={accessToken ? '/dashboard' : '/login'} replace />} />
      </Routes>
    </>
  )
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <ErrorBoundary>
          <AppRoutes />
          <Toaster position="bottom-right" richColors />
        </ErrorBoundary>
      </BrowserRouter>
    </QueryClientProvider>
  )
}
