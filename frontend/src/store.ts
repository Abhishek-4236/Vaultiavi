import { create } from 'zustand'

export interface User {
  id: number
  email: string
}

interface AuthState {
  accessToken: string | null
  user: User | null
  ready: boolean
  setSession: (accessToken: string, refreshToken: string) => void
  setUser: (user: User) => void
  setReady: (ready: boolean) => void
  clear: () => void
}

export const authStore = create<AuthState>((set) => ({
  accessToken: null,
  user: null,
  ready: false,
  setSession: (accessToken, refreshToken) => {
    sessionStorage.setItem('vaultiavi.refresh', refreshToken)
    set({ accessToken })
  },
  setUser: (user) => set({ user }),
  setReady: (ready) => set({ ready }),
  clear: () => {
    sessionStorage.removeItem('vaultiavi.refresh')
    set({ accessToken: null, user: null })
    window.dispatchEvent(new CustomEvent('vaultiavi:logged-out'))
  },
}))

export const useAuth = authStore
