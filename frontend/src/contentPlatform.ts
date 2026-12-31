export function contentPlatform(value: string): string {
  try {
    const url = new URL(value)
    if (!['http:', 'https:'].includes(url.protocol)) return 'Invalid URL'
    const host = url.hostname.toLowerCase().replace(/^www\./, '')
    if (['youtube.com', 'm.youtube.com', 'youtu.be'].includes(host)) return 'YouTube'
    if (host === 'instagram.com' && /^\/reels?\//.test(url.pathname)) return 'Instagram Reel'
    if (host === 'github.com' && url.pathname.split('/').filter(Boolean).length >= 2) return 'GitHub'
    return 'Website'
  } catch { return '' }
}
