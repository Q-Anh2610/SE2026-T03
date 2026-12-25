import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { getAssetClient, getSearchClient } from '../../lib/api/search'
import { AssetDetailView, type DetailState } from '../assets/AssetDetailView'
import { buildFilterDraft, EMPTY_FILTER_FORM, validateListQuery, validateRequest } from './contract'
import { DiscoveryGallery } from './DiscoveryGallery'
import { FilterPanel } from './FilterPanel'
import { SearchForm } from './SearchForm'
import { ActiveCategoryFilter, SearchResults } from './SearchResults'
import { readSearchUrlState, updateSearchLocation, type SearchUrlHistory } from './search-url'
import type { AssetListQuery, SearchRequest, SearchState } from './types'
import './SearchPage.css'

function isNotFoundError(error: unknown): error is { kind: 'not_found'; message: string } {
  return typeof error === 'object' && error !== null && (error as { kind?: unknown }).kind === 'not_found'
    && typeof (error as { message?: unknown }).message === 'string'
}

export function SearchPage() {
  const [initialUrlState] = useState(readSearchUrlState)
  const [query, setQuery] = useState(initialUrlState.query)
  const [queryLanguage, setQueryLanguage] = useState(initialUrlState.queryLanguage)
  const [limit, setLimit] = useState(initialUrlState.limit)
  const [category, setCategory] = useState(initialUrlState.facet)
  const [filters, setFilters] = useState({ ...initialUrlState.filters })
  const [formError, setFormError] = useState('')
  const [state, setState] = useState<SearchState>({ status: 'idle' })
  const [detailState, setDetailState] = useState<DetailState | null>(null)
  const controller = useRef<AbortController | null>(null)
  const detailController = useRef<AbortController | null>(null)
  const lastRequest = useRef<SearchRequest | null>(null)
  const lastListQuery = useRef<AssetListQuery | null>(null)
  const queryInput = useRef<HTMLInputElement | null>(null)
  const filtersDisclosure = useRef<HTMLDetailsElement | null>(null)
  const lastSearchParams = useRef(window.location.search)

  function getFiltersOpen() {
    return Boolean(filtersDisclosure.current?.open)
  }

  function syncUrlState(input: Parameters<typeof updateSearchLocation>[0]) {
    updateSearchLocation(input)
    lastSearchParams.current = window.location.search
  }

  useEffect(() => () => {
    controller.current?.abort()
    detailController.current?.abort()
  }, [])

  async function openDetail(assetId: string) {
    detailController.current?.abort()
    const currentController = new AbortController()
    detailController.current = currentController
    setDetailState({ status: 'loading', assetId })
    try {
      const client = await getAssetClient('success')
      if (currentController.signal.aborted) return
      const response = await client.getAsset(assetId, currentController.signal)
      if (!currentController.signal.aborted) setDetailState({ status: 'success', asset: response.asset })
    } catch (error) {
      if (currentController.signal.aborted) return
      if (isNotFoundError(error)) {
        setDetailState({ status: 'not_found', assetId, message: error.message })
      } else {
        setDetailState({
          status: 'error',
          assetId,
          message: error instanceof Error ? error.message : 'Không thể tải chi tiết asset. Hãy thử lại.',
        })
      }
    }
  }

  function closeDetail() {
    detailController.current?.abort()
    setDetailState(null)
  }

  async function search(input: SearchRequest, history: SearchUrlHistory = 'push', facet = category) {
    let request: SearchRequest
    try {
      request = validateRequest(input)
    } catch (error) {
      setFormError((error as Error).message)
      queryInput.current?.focus()
      return
    }
    syncUrlState({
      mode: 'search',
      query: request.query,
      query_language: request.query_language,
      filters: request.filters,
      limit: request.limit,
      page: request.page ?? 1,
      facet,
      filtersOpen: getFiltersOpen(),
      history,
    })
    controller.current?.abort()
    detailController.current?.abort()
    const currentController = new AbortController()
    controller.current = currentController
    lastRequest.current = request
    setDetailState(null)
    setFormError('')
    setState({ status: 'loading', query: request.query })
    try {
      const client = await getSearchClient('success')
      if (currentController.signal.aborted) return
      const response = await client.search(request, currentController.signal)
      if (!currentController.signal.aborted) setState({ status: 'success', response })
    } catch (error) {
      if (!currentController.signal.aborted) {
        setState({ status: 'error', message: error instanceof Error ? error.message : 'Không thể tìm kiếm. Hãy thử lại.', source: 'search' })
      }
    }
  }

  async function loadAssetCatalog(input: AssetListQuery, history: SearchUrlHistory = 'push', facet = category) {
    let normalized: AssetListQuery
    try {
      normalized = validateListQuery(input)
    } catch (error) {
      setFormError((error as Error).message)
      queryInput.current?.focus()
      return
    }
    syncUrlState({
      mode: 'browse',
      filters: normalized.filters,
      limit: normalized.limit,
      page: normalized.page ?? 1,
      facet,
      filtersOpen: getFiltersOpen(),
      history,
    })
    controller.current?.abort()
    detailController.current?.abort()
    const currentController = new AbortController()
    controller.current = currentController
    lastListQuery.current = normalized
    setDetailState(null)
    setFormError('')
    setState({ status: 'browsing-loading' })
    try {
      const client = await getAssetClient('success')
      if (currentController.signal.aborted) return
      const response = await client.listAssets(normalized, currentController.signal)
      if (!currentController.signal.aborted) setState({ status: 'browsing', response })
    } catch (error) {
      if (!currentController.signal.aborted) {
        setState({ status: 'error', message: error instanceof Error ? error.message : 'Không thể tải danh sách asset. Hãy thử lại.', source: 'browse' })
      }
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const draftFilters = buildFilterDraft(filters)
    const isBrowseContext = state.status === 'browsing' || state.status === 'browsing-loading'
      || (state.status === 'error' && state.source === 'browse')
    if (query.trim() === '' && (isBrowseContext || Object.keys(draftFilters).length > 0)) {
      void loadAssetCatalog({ filters: draftFilters, limit, page: 1 })
      return
    }
    void search({ query, query_language: queryLanguage, filters: draftFilters, limit, page: 1 })
  }

  function retry() {
    if (state.status === 'error' && state.source === 'browse') {
      void loadAssetCatalog(lastListQuery.current!)
      return
    }
    void search(lastRequest.current!)
  }

  function clearQuery(history: SearchUrlHistory = 'push') {
    controller.current?.abort()
    detailController.current?.abort()
    lastRequest.current = null
    lastListQuery.current = null
    setDetailState(null)
    setQuery('')
    setFormError('')
    setState({ status: 'idle' })
    syncUrlState({ mode: null, filters: buildFilterDraft(filters), limit, page: 1, facet: category, filtersOpen: getFiltersOpen(), history })
    queryInput.current?.focus()
  }

  function resetSearch() {
    clearQuery('replace')
    setCategory('')
    setFilters({ ...EMPTY_FILTER_FORM })
    filtersDisclosure.current?.removeAttribute('open')
    syncUrlState({ mode: null, filters: {}, limit, page: 1, facet: '', filtersOpen: false, history: 'replace' })
  }

  function clearApiFilters() {
    setFilters({ ...EMPTY_FILTER_FORM })
    setFormError('')
    if (state.status === 'browsing' || (state.status === 'error' && state.source === 'browse')) {
      void loadAssetCatalog({ filters: {}, limit, page: 1 })
    } else if (state.status === 'success' || (state.status === 'error' && state.source === 'search' && lastRequest.current)) {
      void search({ ...lastRequest.current!, filters: {}, limit, page: 1 })
    } else {
      syncUrlState({ mode: null, filters: {}, limit, page: 1, facet: category, filtersOpen: getFiltersOpen() })
    }
  }

  function clearFilter() {
    updateCategoryFacet('')
    queryInput.current?.focus()
  }

  function selectSuggestedQuery(value: string) {
    setQuery(value)
    setFormError('')
    queryInput.current?.focus()
  }

  function changeLimit(nextLimit: number) {
    setLimit(nextLimit)
    if (state.status === 'browsing' || (state.status === 'error' && state.source === 'browse')) {
      void loadAssetCatalog({ ...lastListQuery.current!, limit: nextLimit, page: 1 })
    }
  }

  function updateCategoryFacet(nextCategory: string) {
    setCategory(nextCategory)
    if (state.status === 'browsing' || state.status === 'browsing-loading' || (state.status === 'error' && state.source === 'browse')) {
      const request = lastListQuery.current
      if (request) {
        syncUrlState({ mode: 'browse', ...request, page: request.page ?? 1, facet: nextCategory, filtersOpen: getFiltersOpen() })
        return
      }
    }
    if (state.status === 'success' || state.status === 'loading' || (state.status === 'error' && state.source === 'search')) {
      const request = lastRequest.current
      if (request) {
        syncUrlState({ mode: 'search', ...request, page: request.page ?? 1, facet: nextCategory, filtersOpen: getFiltersOpen() })
        return
      }
    }
    syncUrlState({ mode: null, filters: buildFilterDraft(filters), limit, page: 1, facet: nextCategory, filtersOpen: getFiltersOpen() })
  }

  const restoreUrlStateRef = useRef<(source: 'initial' | 'history') => void>(() => {})
  const shouldLoadInitialUrlRef = useRef(initialUrlState.mode !== null)

  useEffect(() => {
    restoreUrlStateRef.current = (source) => {
      const { search: params, hash } = window.location
      if (source === 'history' && params === lastSearchParams.current) {
        if (hash === '#search-panel' || hash === '#asset-query') closeDetail()
        return
      }
      lastSearchParams.current = params
      const next = readSearchUrlState()
      setQuery(next.query)
      setQueryLanguage(next.queryLanguage)
      setLimit(next.limit)
      setCategory(next.facet)
      setFilters(next.filters)
      setFormError('')
      setDetailState(null)
      if (filtersDisclosure.current) {
        filtersDisclosure.current.open = next.filtersOpen
      }

      if (next.mode === 'search' && next.query) {
        void search({ query: next.query, query_language: next.queryLanguage, filters: buildFilterDraft(next.filters), limit: next.limit, page: next.page }, 'replace', next.facet)
      } else if (next.mode === 'browse') {
        void loadAssetCatalog({ filters: buildFilterDraft(next.filters), limit: next.limit, page: next.page }, 'replace', next.facet)
      } else {
        controller.current?.abort()
        detailController.current?.abort()
        lastRequest.current = null
        lastListQuery.current = null
        setState({ status: 'idle' })
      }
    }
  })

  function syncFilterDisclosureUrl() {
    const current = readSearchUrlState()
    syncUrlState({
      mode: current.mode,
      query: current.query,
      query_language: current.queryLanguage,
      filters: buildFilterDraft(current.filters),
      limit: current.limit,
      page: current.page,
      facet: current.facet,
      filtersOpen: getFiltersOpen(),
      history: 'replace',
    })
  }

  useEffect(() => {
    const handlePopState = () => restoreUrlStateRef.current('history')
    window.addEventListener('popstate', handlePopState)
    if (shouldLoadInitialUrlRef.current) restoreUrlStateRef.current('initial')
    return () => window.removeEventListener('popstate', handlePopState)
  }, [])

  const isBusy = state.status === 'loading' || state.status === 'browsing-loading'
  const isBrowsing = state.status === 'browsing' || state.status === 'browsing-loading'
    || (state.status === 'error' && state.source === 'browse')
  const activeDetailId = detailState ? (detailState.status === 'success' ? detailState.asset.asset_id : detailState.assetId) : null

  return (
    <div className={`search-page${state.status === 'idle' && !detailState ? ' is-discovering' : ' has-search'}`}>
      {detailState && activeDetailId ? (
        <AssetDetailView
          key={activeDetailId}
          state={detailState}
          onRetry={() => { void openDetail(activeDetailId) }}
          onBack={closeDetail}
        />
      ) : (
        <div className="search-workbench">
          <div className="search-main-content">
            <section className="search-intro" aria-labelledby="search-title">
              <div className="intro-copy">
                <h1 id="search-title">Tìm mô hình 3D <em>từ ý tưởng của bạn.</em></h1>
                <p className="intro-description">Mô tả hình dáng, vật liệu hay không gian. Tìm bằng ảnh khi bạn đã có hình tham chiếu.</p>
              </div>
              <SearchForm
                query={query}
                queryLanguage={queryLanguage}
                formError={formError}
                isBusy={isBusy}
                isBrowsing={isBrowsing}
                inputRef={queryInput}
                onQueryChange={(value) => { setQuery(value); setFormError('') }}
                onQueryLanguageChange={setQueryLanguage}
                onSubmit={submit}
                onClearQuery={() => clearQuery()}
                onBrowse={() => { void loadAssetCatalog({ filters: buildFilterDraft(filters), limit, page: 1 }) }}
              >
                <FilterPanel
                  filters={filters}
                  isBusy={isBusy}
                  disclosureRef={filtersDisclosure}
                  onFieldChange={(key, value) => { setFilters({ ...filters, [key]: value }); setFormError('') }}
                  onReset={clearApiFilters}
                  onToggle={syncFilterDisclosureUrl}
                />
              </SearchForm>
            </section>
            <SearchResults
              state={state}
              category={category}
              limit={limit}
              isBusy={isBusy}
              onLimitChange={changeLimit}
              onCategoryChange={updateCategoryFacet}
              onClearCategory={clearFilter}
              onRetry={retry}
              onReset={resetSearch}
              onOpenDetail={(assetId) => { void openDetail(assetId) }}
              onPageChange={(nextPage) => {
                if (state.status === 'browsing') {
                  void loadAssetCatalog({ ...lastListQuery.current!, page: nextPage })
                } else {
                  void search({ ...lastRequest.current!, page: nextPage })
                }
              }}
            />
            {state.status === 'idle' && <>
              {category && <ActiveCategoryFilter category={category} onClear={clearFilter} />}
              <DiscoveryGallery onSelectQuery={selectSuggestedQuery} />
            </>}
          </div>
        </div>
      )}
    </div>
  )
}
