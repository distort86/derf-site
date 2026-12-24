import Head from 'next/head'
import Link from 'next/link'
import { useRouter } from 'next/router'
import { useTranslation } from 'next-i18next'
import { useEffect, useState } from 'react'
import { serverSideTranslations } from 'next-i18next/serverSideTranslations'

import { useSiteSettings } from '../../context/SiteSettingsContext'
import { fetchEvent } from '../../lib/contentApi'
import { buildPageTitle } from '../../lib/pageTitle'

function formatDate(value, locale) {
  if (!value) return ''
  return new Intl.DateTimeFormat(locale, {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(value))
}

export default function ShowDetailPage() {
  const router = useRouter()
  const { t, i18n } = useTranslation('common')
  const { siteName } = useSiteSettings()
  const [event, setEvent] = useState(null)
  const [missing, setMissing] = useState(false)
  const lang = router.locale || 'en'
  const locale = i18n.language || lang
  const eventId = router.isReady ? Number(router.query.id) : null

  useEffect(() => {
    if (!router.isReady || !eventId) return
    let cancelled = false
    fetchEvent(eventId, lang)
      .then((data) => {
        if (cancelled) return
        setEvent(data)
        setMissing(false)
      })
      .catch(() => {
        if (!cancelled) setMissing(true)
      })
    return () => { cancelled = true }
  }, [eventId, lang, router.isReady])

  const title = event?.title || t('sections.shows')
  const place = [event?.venue, event?.city].filter(Boolean).join(' · ')

  return (
    <>
      <Head>
        <title>{buildPageTitle(title, siteName)}</title>
      </Head>

      <section className="mx-auto max-w-4xl px-4 py-12 md:px-6">
        <Link href="/shows" className="text-sm font-semibold text-zinc-400 underline decoration-white/20 underline-offset-4 hover:text-white">
          {t('actions.allShows')}
        </Link>

        {missing ? (
          <p className="mt-8 text-sm text-zinc-400">{t('empty.events')}</p>
        ) : null}

        {event ? (
          <article className="mt-8 space-y-6">
            {event.image_url ? (
              <img
                src={event.image_url}
                alt=""
                className="w-full rounded-3xl border border-white/10 object-cover shadow-2xl shadow-black/40"
              />
            ) : null}
            <div className="text-xs uppercase tracking-[0.24em] text-zinc-500">{formatDate(event.start_at, locale)}</div>
            <h1 className="font-heading text-4xl text-white md:text-5xl">{event.title}</h1>
            <p className="text-lg text-zinc-300">{place}</p>
            {event.description ? <p className="text-base leading-7 text-zinc-400">{event.description}</p> : null}

            <div className="flex flex-wrap gap-3 pt-2">
              {event.source_url ? (
                <a href={event.source_url} target="_blank" rel="noreferrer" className="rounded-full border border-white/10 bg-white/5 px-4 py-2 text-sm font-semibold text-zinc-100 transition hover:border-white/20 hover:bg-white/10">
                  {t('actions.poster')}
                </a>
              ) : null}
              {event.directions_url ? (
                <a href={event.directions_url} target="_blank" rel="noreferrer" className="rounded-full border border-white/10 bg-white/5 px-4 py-2 text-sm font-semibold text-zinc-100 transition hover:border-white/20 hover:bg-white/10">
                  {t('actions.directions')}
                </a>
              ) : null}
              {event.ticket_url ? (
                <a href={event.ticket_url} target="_blank" rel="noreferrer" className="rounded-full bg-gradient-to-r from-red-600 to-rose-700 px-4 py-2 text-sm font-semibold text-white transition hover:-translate-y-0.5">
                  {event.ticket_url.startsWith('tel:') ? t('actions.reserveTable') : t('actions.tickets')}
                </a>
              ) : null}
            </div>
          </article>
        ) : null}
      </section>
    </>
  )
}

export async function getStaticPaths() {
  return {
    paths: [],
    fallback: 'blocking',
  }
}

export async function getStaticProps({ locale }) {
  return {
    props: {
      ...(await serverSideTranslations(locale || 'en', ['common'])),
    },
  }
}