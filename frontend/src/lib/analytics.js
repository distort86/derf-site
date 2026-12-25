import { API_BASE_URL } from './api'

const VISITOR_KEY = 'derf_visitor'
const externalSent = { yandex: '', google: '' }

function matchedEnv(value, pattern) {
  const text = typeof value === 'string' ? value : ''
  return pattern.test(text) ? text : ''
}

// Next.js inlines only these direct property reads. Looking the name up
// through a variable leaves the browser with an empty environment.
export const YANDEX_COUNTER_ID = matchedEnv(process.env.NEXT_PUBLIC_YM_ID, /^\d{5,12}$/)
export const GOOGLE_COUNTER_ID = matchedEnv(process.env.NEXT_PUBLIC_GA_ID, /^G-[A-Z0-9]+$/)

export function externalCounterIds() {
  return { yandex: YANDEX_COUNTER_ID, google: GOOGLE_COUNTER_ID }
}

export function normalizeTrackedPath(url) {
  let path = String(url || '/').split('?')[0].split('#')[0] || '/'
  if (!path.startsWith('/')) path = `/${path}`
  path = path.replace(/^\/(en|ru)(?=\/|$)/, '')
  return path || '/'
}

export function currentVisitorId() {
  if (typeof window === 'undefined') return ''
  const existing = window.localStorage.getItem(VISITOR_KEY)
  if (existing && /^[0-9a-f-]{36}$/i.test(existing)) return existing
  const created = window.crypto.randomUUID()
  window.localStorage.setItem(VISITOR_KEY, created)
  return created
}

export function pageViewUrl({ path, lang, referrer, visitorId }) {
  const params = new URLSearchParams({
    path: normalizeTrackedPath(path),
    lang: lang || 'en',
    vid: visitorId,
  })
  if (referrer) params.set('ref', referrer)
  return `${API_BASE_URL}/api/v1/analytics/hit?${params.toString()}`
}

export function sendPageView({ path, lang, referrer }) {
  if (typeof window === 'undefined') return
  const url = pageViewUrl({
    path,
    lang,
    referrer: referrer === undefined ? window.document.referrer || '' : referrer,
    visitorId: currentVisitorId(),
  })
  window.fetch(url, {
    method: 'GET',
    keepalive: true,
    credentials: 'omit',
    cache: 'no-store',
  }).catch(() => {})
}

export function sendExternalHit(path) {
  if (typeof window === 'undefined') return
  const trackedPath = normalizeTrackedPath(path)
  const location = `${window.location.origin}${trackedPath}`
  if (YANDEX_COUNTER_ID && typeof window.ym === 'function' && externalSent.yandex !== trackedPath) {
    window.ym(Number(YANDEX_COUNTER_ID), 'hit', location)
    externalSent.yandex = trackedPath
  }
  if (GOOGLE_COUNTER_ID && typeof window.gtag === 'function' && externalSent.google !== trackedPath) {
    window.gtag('event', 'page_view', {
      page_path: trackedPath,
      page_location: location,
    })
    externalSent.google = trackedPath
  }
}
