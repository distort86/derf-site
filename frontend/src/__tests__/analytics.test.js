const fs = require('fs')
const path = require('path')

import { externalCounterIds, normalizeTrackedPath, pageViewUrl } from '../lib/analytics'

describe('visit analytics', () => {
  it('keeps the hit on a GET URL and drops the query from the path', () => {
    const url = pageViewUrl({
      path: '/shows?ticket=1',
      lang: 'ru',
      referrer: 'https://t.me/derf',
      visitorId: '11111111-1111-4111-8111-111111111111',
    })

    expect(url).toContain('/api/v1/analytics/hit?')
    expect(url).toContain('path=%2Fshows')
    expect(url).not.toContain('ticket')
    expect(url).toContain('lang=ru')
    expect(url).toContain('vid=11111111-1111-4111-8111-111111111111')
    expect(url).toContain('ref=https%3A%2F%2Ft.me%2Fderf')
  })

  it('normalizes a hash route to a site path', () => {
    expect(normalizeTrackedPath('/music#live')).toBe('/music')
    expect(normalizeTrackedPath('')).toBe('/')
    expect(normalizeTrackedPath('/ru/music')).toBe('/music')
    expect(normalizeTrackedPath('/ru')).toBe('/')
  })

  it('leaves external counters unset until a build has real ids', () => {
    expect(externalCounterIds()).toEqual({ yandex: '', google: '' })
    const source = fs.readFileSync(path.join(__dirname, '../lib/analytics.js'), 'utf8')
    expect(source).toContain('process.env.NEXT_PUBLIC_YM_ID')
    expect(source).toContain('process.env.NEXT_PUBLIC_GA_ID')
    expect(source).not.toContain('process.env[name]')
  })
})