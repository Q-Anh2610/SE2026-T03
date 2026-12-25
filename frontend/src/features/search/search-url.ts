import type { FilterFormValues } from './contract'
import type { AssetFilters, QueryLanguage } from './types'

type SearchUrlMode = 'search' | 'browse' | null
export type SearchUrlHistory = 'push' | 'replace'

interface SearchUrlState {
  mode: SearchUrlMode
  query: string
  queryLanguage?: QueryLanguage
  limit: number
  page: number
  facet: string
  filtersOpen: boolean
  filters: FilterFormValues
}

const FILTER_QUERY_PARAMS = [
  ['category', 'filter_category'],
  ['format', 'filter_format'],
  ['license', 'filter_license'],
  ['face_count_min', 'filter_face_count_min'],
  ['face_count_max', 'filter_face_count_max'],
] as const

/** API mock và RRF từ chối field lạ, nên chỉ bật cờ này khi API nhận `query_language`. */
export function isQueryLanguageEnabled() {
  return import.meta.env.VITE_QUERY_LANGUAGE === 'true'
}

export function parseQueryLanguage(value: string | null): QueryLanguage | undefined {
  return isQueryLanguageEnabled() && (value === 'vi' || value === 'en') ? value : undefined
}

function positiveIntegerParam(value: string | null, fallback: number) {
  const parsed = value === null ? Number.NaN : Number(value)
  return Number.isSafeInteger(parsed) && parsed > 0 ? parsed : fallback
}

export function readSearchUrlState(): SearchUrlState {
  const params = new URLSearchParams(window.location.search)
  const rawQuery = params.get('q') ?? ''
  const mode: SearchUrlMode = params.get('mode') === 'browse'
    ? 'browse'
    : params.get('mode') === 'search' && rawQuery ? 'search' : null
  const limit = positiveIntegerParam(params.get('limit'), 12)
  const filters: FilterFormValues = {
    category: params.get('filter_category') ?? '',
    format: params.get('filter_format') ?? '',
    license: params.get('filter_license') ?? '',
    face_count_min: params.get('filter_face_count_min') ?? '',
    face_count_max: params.get('filter_face_count_max') ?? '',
  }
  const hasFilters = Object.values(filters).some((value) => value.trim() !== '')

  return {
    mode,
    query: mode === 'browse' ? '' : rawQuery,
    queryLanguage: parseQueryLanguage(params.get('lang')),
    limit: [2, 6, 12, 24].includes(limit) ? limit : 12,
    page: positiveIntegerParam(params.get('page'), 1),
    facet: params.get('facet') ?? '',
    filtersOpen: params.get('filters_open') === '1'
      || (params.get('filters_open') !== '0' && hasFilters),
    filters,
  }
}

export function updateSearchLocation(input: {
  mode: SearchUrlMode
  query?: string
  query_language?: QueryLanguage
  filters: AssetFilters
  limit: number
  page: number
  facet: string
  filtersOpen: boolean
  history?: SearchUrlHistory
}) {
  const url = new URL(window.location.href)
  const params = url.searchParams
  for (const key of ['q', 'lang', 'mode', 'limit', 'page', 'facet', 'filters_open', ...FILTER_QUERY_PARAMS.map(([, param]) => param)]) {
    params.delete(key)
  }

  if (input.mode) params.set('mode', input.mode)
  if (input.mode === 'search' && input.query) params.set('q', input.query)
  if (input.mode === 'search' && input.query_language) params.set('lang', input.query_language)
  if (input.limit !== 12) params.set('limit', String(input.limit))
  if (input.page > 1) params.set('page', String(input.page))
  if (input.facet) params.set('facet', input.facet)
  params.set('filters_open', input.filtersOpen ? '1' : '0')
  for (const [key, param] of FILTER_QUERY_PARAMS) {
    const value = input.filters[key]
    if (value !== null && value !== undefined && !(typeof value === 'number' && !Number.isFinite(value)) && String(value).trim() !== '') {
      params.set(param, String(value))
    }
  }

  const nextUrl = `${url.pathname}${url.search}${url.hash}`
  const currentUrl = `${window.location.pathname}${window.location.search}${window.location.hash}`
  if (nextUrl === currentUrl) return

  if (input.history === 'replace') {
    window.history.replaceState(window.history.state, '', nextUrl)
  } else {
    window.history.pushState(window.history.state, '', nextUrl)
  }
}
