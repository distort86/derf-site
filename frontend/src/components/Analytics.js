import Script from 'next/script'
import { useRouter } from 'next/router'
import { useEffect, useRef } from 'react'

import {
  GOOGLE_COUNTER_ID,
  YANDEX_COUNTER_ID,
  normalizeTrackedPath,
  sendExternalHit,
  sendPageView,
} from '../lib/analytics'

export default function Analytics() {
  const router = useRouter()
  const pathRef = useRef('/')
  const localeRef = useRef(router.locale || 'en')
  const lastHit = useRef({ key: '', at: 0 })
  localeRef.current = router.locale || 'en'

  useEffect(() => {
    if (!router.isReady) return undefined

    const remember = (url, notifyExternal) => {
      const path = normalizeTrackedPath(url)
      const key = `${localeRef.current}|${path}`
      const now = Date.now()
      const isLanding = lastHit.current.at === 0
      pathRef.current = path
      if (lastHit.current.key !== key || now - lastHit.current.at >= 1500) {
        lastHit.current = { key, at: now }
        sendPageView({
          path,
          lang: localeRef.current,
          referrer: isLanding ? window.document.referrer || '' : '',
        })
      }
      if (notifyExternal) sendExternalHit(path)
    }

    remember(router.asPath, false)
    const onRoute = (url) => {
      window.setTimeout(() => remember(url, true), 0)
    }
    router.events.on('routeChangeComplete', onRoute)
    return () => router.events.off('routeChangeComplete', onRoute)
  }, [router.isReady, router.events])

  return (
    <>
      {YANDEX_COUNTER_ID ? (
        <Script
          id="yandex-metrika"
          strategy="afterInteractive"
          onLoad={() => sendExternalHit(pathRef.current)}
        >
          {`(function(m,e,t,r,i,k,a){m[i]=m[i]||function(){(m[i].a=m[i].a||[]).push(arguments)};
m[i].l=1*new Date();k=e.createElement(t),a=e.getElementsByTagName(t)[0],k.async=1,k.src=r,a.parentNode.insertBefore(k,a)})
(window, document, "script", "https://mc.yandex.ru/metrika/tag.js", "ym");
ym(${YANDEX_COUNTER_ID}, "init", {defer:true, clickmap:true, trackLinks:true, accurateTrackBounce:true, webvisor:false});`}
        </Script>
      ) : null}
      {GOOGLE_COUNTER_ID ? (
        <>
          <Script src={`https://www.googletagmanager.com/gtag/js?id=${GOOGLE_COUNTER_ID}`} strategy="afterInteractive" />
          <Script id="ga4" strategy="afterInteractive" onLoad={() => sendExternalHit(pathRef.current)}>
            {`window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}window.gtag=gtag;gtag('js', new Date());gtag('config', '${GOOGLE_COUNTER_ID}', {send_page_view:false});`}
          </Script>
        </>
      ) : null}
    </>
  )
}
