import Head from 'next/head'
import Link from 'next/link'
import { useEffect, useState } from 'react'
import { useTranslation } from 'next-i18next'
import { serverSideTranslations } from 'next-i18next/serverSideTranslations'

import { useAuth } from '../context/AuthContext'
import { useSiteSettings } from '../context/SiteSettingsContext'
import { api } from '../lib/api'
import { externalCounterIds } from '../lib/analytics'
import { buildPageTitle } from '../lib/pageTitle'

function Metric({ label, value }) {
  return (
    <article className="rounded-3xl border border-white/10 bg-white/[0.03] p-6">
      <div className="text-xs uppercase tracking-[0.24em] text-zinc-500">{label}</div>
      <div className="mt-3 text-4xl font-semibold text-white">{value}</div>
    </article>
  )
}

function Rows({ title, rows, labelKey }) {
  return (
    <section className="rounded-3xl border border-white/10 bg-white/[0.03] p-6">
      <h2 className="text-xs uppercase tracking-[0.24em] text-zinc-500">{title}</h2>
      {rows.length ? (
        <ul className="mt-4 space-y-3">
          {rows.map((row) => (
            <li key={row[labelKey]} className="flex items-center justify-between gap-4 text-sm">
              <span className="truncate text-zinc-200">{row[labelKey]}</span>
              <span className="text-zinc-400">{row.views}</span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-4 text-sm text-zinc-500">—</p>
      )}
    </section>
  )
}

export default function Stats() {
  const { t } = useTranslation('common')
  const { siteName } = useSiteSettings()
  const { user, loading: authLoading } = useAuth()
  const [summary, setSummary] = useState(null)
  const [failed, setFailed] = useState(false)
  const counters = externalCounterIds()
  const isAdmin = Boolean(user?.is_superuser)

  useEffect(() => {
    if (!isAdmin) {
      setSummary(null)
      setFailed(false)
      return undefined
    }
    let cancelled = false
    api.get('/api/v1/analytics/summary', { params: { days: 30 } })
      .then(({ data }) => {
        if (!cancelled) setSummary(data)
      })
      .catch(() => {
        if (!cancelled) setFailed(true)
      })
    return () => {
      cancelled = true
    }
  }, [isAdmin])

  return (
    <>
      <Head>
        <title>{buildPageTitle(t('stats.title'), siteName)}</title>
        <meta name="robots" content="noindex" />
      </Head>

      <section className="mx-auto max-w-7xl px-4 py-12 md:px-6">
        <h1 className="font-heading text-5xl tracking-[0.12em] text-white">{t('stats.title')}</h1>

        {authLoading ? <p className="mt-8 text-sm text-zinc-500">{t('stats.loading')}</p> : null}

        {!authLoading && !user ? (
          <p className="mt-8 text-sm text-zinc-400">
            {t('stats.loginRequired')}{' '}
            <Link href="/login" className="text-zinc-200 underline decoration-white/20 underline-offset-4">
              {t('stats.signIn')}
            </Link>
          </p>
        ) : null}

        {!authLoading && user && !isAdmin ? (
          <p className="mt-8 text-sm text-zinc-400">{t('stats.forbidden')}</p>
        ) : null}

        {isAdmin ? (
          <>
            <p className="mt-4 max-w-2xl text-sm leading-6 text-zinc-400">{t('stats.lead')}</p>
            <p className="mt-3 max-w-2xl text-sm leading-6 text-zinc-500">
              {counters.yandex || counters.google ? t('stats.externalOn') : t('stats.externalOff')}
            </p>

            {failed ? <p className="mt-8 text-sm text-zinc-400">{t('stats.unavailable')}</p> : null}
            {!failed && !summary ? <p className="mt-8 text-sm text-zinc-500">{t('stats.loading')}</p> : null}
            {summary && summary.pageviews === 0 ? <p className="mt-8 text-sm text-zinc-400">{t('stats.empty')}</p> : null}

            {summary ? (
              <>
                <div className="mt-8 grid gap-5 md:grid-cols-3">
                  <Metric label={t('stats.pageviews')} value={summary.pageviews} />
                  <Metric label={t('stats.visitors')} value={summary.visitors} />
                  <Metric label={t('stats.direct')} value={summary.direct} />
                </div>
                <div className="mt-5 grid gap-5 lg:grid-cols-3">
                  <Rows title={t('stats.pages')} rows={summary.by_path} labelKey="path" />
                  <Rows title={t('stats.languages')} rows={summary.by_lang} labelKey="lang" />
                  <Rows title={t('stats.referrers')} rows={summary.by_referrer} labelKey="host" />
                </div>
              </>
            ) : null}
          </>
        ) : null}
      </section>
    </>
  )
}

export async function getStaticProps({ locale }) {
  return {
    props: {
      ...(await serverSideTranslations(locale || 'en', ['common'])),
    },
  }
}
