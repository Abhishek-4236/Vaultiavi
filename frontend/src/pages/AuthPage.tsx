import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight, ShieldCheck } from 'lucide-react'
import { toast } from 'sonner'
import { api, apiError } from '../api'
import { authStore } from '../store'

export function AuthPage({ mode }: { mode: 'login' | 'register' }) {
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const isRegister = mode === 'register'

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setError('')
    if (!email.includes('@')) return setError('Enter a valid email address.')
    if (isRegister && password.length < 12) return setError('Use at least 12 characters for your password.')
    if (!isRegister && !password) return setError('Enter your password.')
    setBusy(true)
    try {
      if (isRegister) {
        await api.post('/auth/register', { email, password })
        toast.success('Account created. Sign in to open your vault.')
        navigate('/login', { replace: true })
      } else {
        const { data } = await api.post('/auth/login', { email, password })
        authStore.getState().setSession(data.access_token, data.refresh_token)
        const account = await api.get('/auth/me')
        authStore.getState().setUser(account.data)
        authStore.getState().setReady(true)
        navigate('/dashboard', { replace: true })
        toast.success('Welcome back.')
      }
    } catch (requestError) {
      setError(apiError(requestError))
    } finally {
      setBusy(false)
    }
  }
  return (
    <main className="auth-screen">
      <div className="auth-art">
        <div className="auth-brand"><div className="brand-mark"><span /><span /><span /></div><span>vault<span className="brand-light">avi</span></span></div>
        <div className="auth-art-copy">
          <span className="eyebrow">YOUR LEARNING, REMEMBERED</span>
          <h1>Turn what you watch into what you <em>know.</em></h1>
          <p>One trusted place for the tools, ideas, and resources hiding in the videos you save.</p>
          <div className="auth-proof"><ShieldCheck size={17} /><span>Claims are checked against evidence—not just a working link.</span></div>
        </div>
        <div className="auth-art-footer">A little more signal. A lot less lost.</div>
      </div>
      <section className="auth-form-side">
        <div className="auth-form-wrap">
          <span className="eyebrow">{isRegister ? 'START YOUR PERSONAL VAULT' : 'WELCOME BACK'}</span>
          <h2>{isRegister ? 'Create your account' : 'Sign in to VaultAvi'}</h2>
          <p className="auth-subtitle">{isRegister ? 'Save the useful things you learn, all in one place.' : 'Your saved discoveries are right where you left them.'}</p>
          <form onSubmit={submit} className="form-stack">
            <label className="field-label">Email address<input autoComplete="email" type="email" required value={email} onChange={(event) => setEmail(event.target.value)} placeholder="you@example.com" /></label>
            <label className="field-label">Password<input autoComplete={isRegister ? 'new-password' : 'current-password'} type="password" required minLength={isRegister ? 12 : 1} maxLength={128} value={password} onChange={(event) => setPassword(event.target.value)} placeholder={isRegister ? 'At least 12 characters' : 'Your password'} /></label>
            {isRegister && <span className="field-hint">Use at least 12 characters.</span>}
            {error && <div role="alert" className="inline-error">{error}</div>}
            <button className="button button-primary button-wide" disabled={busy}>{busy ? <><span className="spinner small" /> Please wait…</> : <>{isRegister ? 'Create account' : 'Sign in'} <ArrowRight size={16} /></>}</button>
          </form>
          <div className="auth-switch">{isRegister ? 'Already have a vault?' : 'New to VaultAvi?'} <Link to={isRegister ? '/login' : '/register'}>{isRegister ? 'Sign in' : 'Create an account'}</Link></div>
          <p className="auth-footnote">Your vault is private and scoped to your account.</p>
        </div>
      </section>
    </main>
  )
}
