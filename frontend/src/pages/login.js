import Head from 'next/head'
import { useRouter } from 'next/router'
import { useState } from 'react'
import { useTranslation } from 'next-i18next'
import { serverSideTranslations } from 'next-i18next/serverSideTranslations'

import { useAuth } from '../context/AuthContext'
import { useSiteSettings } from '../context/SiteSettingsContext'
import { buildPageTitle } from '../lib/pageTitle'

export default function Login() {
  const router = useRouter()
  const { t } = useTranslation('common')
  const { siteName } = useSiteSettings()
  const { login } = useAuth()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)

  const submit = async (event) => {
    event.preventDefault()
    setPending(true)
    setError('')
    try {
      const user = await login(username, password)
      if (!user.is_superuser) {
        setError(t('auth.notAdmin'))
        return
      }
      await router.push('/stats')
    } catch {
      setError(t('auth.failed'))
    } finally {
      setPending(false)
    }
  }

  return (
    <>
      <Head>
        <title>{buildPageTitle(t('pages.login'), siteName)}</title>
        <meta name="robots" content="noindex" />
      </Head>

      <section className="mx-auto max-w-md px-4 py-12 md:px-6">
        <h1 className="font-heading text-5xl tracking-[0.12em] text-white">{t('pages.login')}</h1>
        <form className="mt-8 space-y-4" onSubmit={submit}>
          <label className="block text-sm text-zinc-300">
            {t('auth.username')}
            <input
              className="mt-2 w-full rounded-2xl border border-white/10 bg-white/5 px-4 py-3 text-white"
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              autoComplete="username"
              required
            />
          </label>
          <label className="block text-sm text-zinc-300">
            {t('auth.password')}
            <input
              className="mt-2 w-full rounded-2xl border border-white/10 bg-white/5 px-4 py-3 text-white"
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete="current-password"
              required
            />
          </label>
          {error ? <p className="text-sm text-red-300">{error}</p> : null}
          <button
            type="submit"
            disabled={pending}
            className="rounded-full bg-gradient-to-r from-red-600 to-rose-700 px-5 py-2 text-sm font-semibold text-white disabled:opacity-60"
          >
            {t('actions.signIn')}
          </button>
        </form>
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
