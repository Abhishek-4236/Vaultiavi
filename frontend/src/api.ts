import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios'
import { authStore } from './store'

const baseURL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api/v1'

export const api = axios.create({
  baseURL,
  timeout: 30_000,
  headers: { Accept: 'application/json' },
})

let refreshInFlight: Promise<string> | null = null

api.interceptors.request.use((config) => {
  const accessToken = authStore.getState().accessToken
  if (accessToken) config.headers.Authorization = `Bearer ${accessToken}`
  return config
})

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const request = error.config as (InternalAxiosRequestConfig & { _retried?: boolean }) | undefined
    // The knowledge API can reject its separate API key with 401.
    if (error.response?.status === 401 && request?.headers['X-Vault-API-Key'] !== undefined &&
      apiError(error).toLowerCase().includes('api key')) return Promise.reject(error)
    if (error.response?.status === 401 && request?._retried) {
      authStore.getState().clear()
      return Promise.reject(error)
    }
    if (error.response?.status !== 401 || !request || request._retried ||
      request.url?.includes('/auth/login') || request.url?.includes('/auth/register') ||
      request.url?.includes('/auth/refresh')) {
      return Promise.reject(error)
    }
    const refreshToken = sessionStorage.getItem('vaultiavi.refresh')
    if (!refreshToken) {
      authStore.getState().clear()
      return Promise.reject(error)
    }
    request._retried = true
    try {
      if (!refreshInFlight) {
        refreshInFlight = axios.post(`${baseURL}/auth/refresh`, { refresh_token: refreshToken }, { timeout: 15_000 })
          .then(({ data }) => {
            authStore.getState().setSession(data.access_token, data.refresh_token)
            return data.access_token as string
          })
          .finally(() => { refreshInFlight = null })
      }
      const newToken = await refreshInFlight
      request.headers.Authorization = `Bearer ${newToken}`
      return api(request)
    } catch (refreshError) {
      authStore.getState().clear()
      return Promise.reject(refreshError)
    }
  },
)

export function apiError(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.error?.message ?? error.response?.data?.detail
    if (typeof detail === 'string') return detail
    if (error.code === 'ERR_NETWORK') return 'Could not reach the API. Check that the backend is running and CORS includes this site.'
  }
  return error instanceof Error ? error.message : 'Something went wrong. Please try again.'
}

export function isSafeLink(value: string | null | undefined): value is string {
  return !!value && /^https?:\/\//i.test(value)
}

export interface Evidence {
  source_url: string | null
  evidence_type: string | null
  evidence_text: string | null
  collected_at?: string | null
}

export interface Resource {
  scam_signals?: string[]
  last_checked_at?: string | null
  timestamp_seconds?: number | null
  extraction_source?: string | null
  extraction_confidence?: number | null
  updated_at?: string | null
  created_at?: string | null
  id: number
  video_id: number
  resource_type: string
  name: string
  url: string | null
  description: string | null
  claim: string | null
  verification_status: string | null
  claim_type?: string | null
  url_source?: string | null
  verification_notes?: string | null
  confidence_score: number | null
  claim_verdict?: string | null
  claim_explanation?: string | null
  claim_quote?: string | null
  category?: string | null
  notes?: string | null
  is_favorite?: boolean
  is_archived?: boolean
  tags: string[]
  evidence?: Evidence[]
}

export interface VisualReview {
  visual_style: string
  frame_observations: { timestamp_seconds: number; observation: string }[]
  cover_vs_video: string
  cover_notes: string
  speech_vs_captions: string
  speech_notes: string
  post_caption_vs_video: string
  post_caption_notes: string
  discrepancies: string[]
  limitations: string[]
}

export interface Video {
  transcript?: string
  analysis_metadata?: { key_points?: string[]; topics?: string[]; technologies?: string[];
    visual_review?: VisualReview | null; content_type?: string; link_request?: string; detected_link_count?: number;
    purpose?: string; steps?: string[]; advantages?: string[]; limitations?: string[]; risks?: string[];
    conclusion?: string; platform_details?: Record<string, string | null> }
  video_id: number
  youtube_video_id: string
  url: string
  title: string | null
  summary: string | null
  platform: string
  warnings: string[]
  caption_match: boolean | null
  caption_similarity: number | null
  processing_steps?: Record<string, string>
  created_at: string
}

export interface Collection {
  id: number
  name: string
  created_at: string
  resource_ids: number[]
}
