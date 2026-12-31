import { Component, type ErrorInfo, type ReactNode } from 'react'

interface Props { children: ReactNode }
interface State { failed: boolean }

export class ErrorBoundary extends Component<Props, State> {
  state: State = { failed: false }

  static getDerivedStateFromError(): State {
    return { failed: true }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('VaultAvi UI error', error.message, info.componentStack)
  }

  render() {
    if (this.state.failed) {
      return (
        <main className="fatal-screen">
          <div className="fatal-card">
            <span className="eyebrow">Something went wrong</span>
            <h1>This view couldn’t load.</h1>
            <p>Your saved vault data is still on the server. Refresh the page to try again.</p>
            <button className="button button-primary" onClick={() => window.location.reload()}>Reload app</button>
          </div>
        </main>
      )
    }
    return this.props.children
  }
}
