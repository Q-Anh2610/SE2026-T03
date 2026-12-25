import { AssetCard } from './AssetCard'
import { Pagination } from './Pagination'
import { SearchResultsGuide } from './SearchResultsGuide'
import type { SearchResponse, SearchState } from './types'

function assetGridClass(count: number) {
  return count <= 2 ? `asset-grid asset-grid--count-${count}` : 'asset-grid'
}

export function ActiveCategoryFilter({ category, onClear }: { category: string; onClear: () => void }) {
  return (
    <div className="active-filter">
      <span>Đang lọc: <strong>{category}</strong> · chỉ trong trang đã nhận</span>
      <button type="button" onClick={onClear}>Xóa bộ lọc</button>
    </div>
  )
}

function SearchSessionDetails({ response }: { response: SearchResponse }) {
  return (
    <details className="response-details">
      <summary>Thông tin phiên tìm kiếm</summary>
      <dl>
        <div><dt>Dữ liệu</dt><dd>{response.mock ? 'Minh họa (mock)' : 'API khai báo không dùng mock'}</dd></div>
        <div><dt>Query ID</dt><dd>{response.query_id}</dd></div>
        <div><dt>Event ID</dt><dd>{response.search_event_id}</dd></div>
        <div><dt>Model</dt><dd>{response.versions.model_version}</dd></div>
        <div><dt>Index</dt><dd>{response.versions.index_version}</dd></div>
        <div><dt>Cấu hình</dt><dd>{response.versions.config_version}</dd></div>
        {!response.mock && <div><dt>Dataset snapshot</dt><dd>{response.versions.dataset_snapshot}</dd></div>}
      </dl>
    </details>
  )
}

interface SearchResultsProps {
  state: SearchState
  /** Facet danh mục, chỉ lọc trong trang đã nhận. */
  category: string
  limit: number
  isBusy: boolean
  onLimitChange: (limit: number) => void
  onCategoryChange: (category: string) => void
  onClearCategory: () => void
  onRetry: () => void
  onReset: () => void
  onOpenDetail: (assetId: string) => void
  onPageChange: (page: number) => void
}

/** Vùng thông báo trạng thái cho trình đọc màn hình và khu kết quả (ẩn khi idle). */
export function SearchResults({
  state, category, limit, isBusy,
  onLimitChange, onCategoryChange, onClearCategory, onRetry, onReset, onOpenDetail, onPageChange,
}: SearchResultsProps) {
  const isCatalogView = state.status === 'browsing' || state.status === 'browsing-loading'
    || (state.status === 'error' && state.source === 'browse')
  const results = state.status === 'success' ? state.response.results : []
  const catalogItems = state.status === 'browsing' ? state.response.items : []
  const sourceAssets = state.status === 'success' ? results.map(({ asset }) => asset) : catalogItems
  const categories = [...new Set(sourceAssets.map((asset) => asset.category).filter((value): value is string => Boolean(value)))]
  if (category && !categories.includes(category)) categories.push(category)
  const visibleResults = results.filter(({ asset }) => !category || asset.category === category)
  const visibleCatalogItems = catalogItems.filter((asset) => !category || asset.category === category)
  const visibleCount = state.status === 'success' ? visibleResults.length : visibleCatalogItems.length
  const pageCount = state.status === 'success' ? results.length : catalogItems.length
  const rejectedByThreshold = state.status === 'success' && !state.response.mock && state.response.threshold_decision?.state === 'rejected_by_threshold'
  const pagination = state.status === 'success' || state.status === 'browsing' ? state.response.pagination : null

  return (
    <>
      <div role="status" aria-live="polite" aria-atomic="true" className="visually-hidden">
        {state.status === 'loading' && `Đang tìm kết quả cho “${state.query}”…`}
        {state.status === 'browsing-loading' && 'Đang tải danh sách asset…'}
        {state.status === 'success' && `Có ${visibleResults.length} kết quả cho “${state.response.query}”.`}
        {state.status === 'browsing' && `Đang hiển thị ${visibleCatalogItems.length} asset trong danh sách.`}
      </div>
      {state.status !== 'idle' && <section className="results-section" aria-labelledby="results-title" aria-busy={isBusy}>
        <div className="results-heading">
          <div className="results-summary">
            <h2 id="results-title">{isCatalogView ? 'Danh sách asset' : 'Kết quả tìm kiếm'}</h2>
            {(state.status === 'success' || state.status === 'browsing') && (
              <p>{visibleCount} / {pageCount} asset trong {isCatalogView ? 'trang' : 'kết quả'}</p>
            )}
          </div>
          <label className="limit-label" htmlFor="limit">
            <span className="visually-hidden">Số kết quả</span>
            <select id="limit" value={limit} disabled={isBusy} onChange={(event) => onLimitChange(Number(event.target.value))}>
              <option value={2}>2 asset</option>
              <option value={6}>6 asset</option>
              <option value={12}>12 asset</option>
              <option value={24}>24 asset</option>
            </select>
          </label>
        </div>
        {(state.status === 'success' || state.status === 'browsing' || category) && (
          <div className="category-tabs" role="group" aria-label="Lọc danh mục trong trang">
            <button type="button" aria-pressed={!category} onClick={() => onCategoryChange('')}>Tất cả</button>
            {categories.map((value) => <button type="button" key={value} aria-pressed={category === value} onClick={() => onCategoryChange(value)}>{value}</button>)}
          </div>
        )}
        {state.status === 'success' && <SearchResultsGuide results={visibleResults} mock={state.response.mock} />}
        {category && <ActiveCategoryFilter category={category} onClear={onClearCategory} />}
        {isBusy && <>
          <p className="loading-message" aria-hidden="true">{state.status === 'browsing-loading' ? 'Đang tải danh sách asset…' : 'Đang tìm asset…'}</p>
          <div className="loading-grid" aria-hidden="true">{[1, 2, 3].map((value) => <div className="skeleton-card" key={value}><div /><span /><span /></div>)}</div>
        </>}
        {state.status === 'error' && (
          <div className="empty-state error-state" role="alert">
            <h3>Chưa thể lấy kết quả</h3>
            <p>{state.message}</p>
            <button className="primary-button" type="button" onClick={onRetry}>Thử lại</button>
          </div>
        )}
        {rejectedByThreshold && visibleCount === 0 && (
          <div className="empty-state">
            <h3>Chưa có kết quả đạt ngưỡng theo cấu hình hiện tại</h3>
            <p>Thử đổi từ khóa hoặc bỏ bộ lọc đang chọn.</p>
            <button type="button" onClick={onReset}>Xóa tìm kiếm và bộ lọc</button>
          </div>
        )}
        {(state.status === 'success' || state.status === 'browsing') && visibleCount === 0 && !rejectedByThreshold && (
          <div className="empty-state">
            <h3>Chưa có asset phù hợp</h3>
            <p>{isCatalogView ? 'Kiểm tra cách viết bộ lọc hoặc đặt lại bộ lọc API để xem thư viện.' : 'Thử mô tả ngắn hơn hoặc xóa bộ lọc đang chọn.'}</p>
            <button type="button" onClick={onReset}>Xóa tìm kiếm và bộ lọc</button>
          </div>
        )}
        {state.status === 'success' && visibleResults.length > 0 && (
          <ul className={assetGridClass(visibleResults.length)} aria-label="Kết quả asset">
            {visibleResults.map((result) => (
              <AssetCard
                key={`${state.response.search_event_id}-${result.asset.asset_id}`}
                result={result}
                feedback={{ eventId: state.response.search_event_id, mock: state.response.mock }}
                onOpenDetail={onOpenDetail}
              />
            ))}
          </ul>
        )}
        {state.status === 'browsing' && visibleCatalogItems.length > 0 && (
          <ul className={assetGridClass(visibleCatalogItems.length)} aria-label="Kết quả asset">
            {visibleCatalogItems.map((asset) => (
              <AssetCard
                key={asset.asset_id}
                asset={asset}
                onOpenDetail={onOpenDetail}
              />
            ))}
          </ul>
        )}
        {pagination && (
          <Pagination
            className="search-pagination"
            ariaLabel="Phân trang kết quả"
            page={pagination.page}
            pages={Math.max(1, pagination.pages)}
            hasNext={pagination.has_next}
            disabled={isBusy}
            summary={`Trang ${pagination.page} / ${Math.max(1, pagination.pages)} · ${pagination.total} kết quả`}
            onPageChange={onPageChange}
          />
        )}
        {state.status === 'success' && <SearchSessionDetails response={state.response} />}
      </section>}
    </>
  )
}
