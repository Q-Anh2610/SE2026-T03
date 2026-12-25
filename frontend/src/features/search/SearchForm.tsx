import type { FormEvent, ReactNode, RefObject } from 'react'
import { isQueryLanguageEnabled, parseQueryLanguage } from './search-url'
import type { QueryLanguage } from './types'

interface SearchFormProps {
  query: string
  queryLanguage?: QueryLanguage
  formError: string
  isBusy: boolean
  isBrowsing: boolean
  inputRef: RefObject<HTMLInputElement | null>
  onQueryChange: (value: string) => void
  onQueryLanguageChange: (value?: QueryLanguage) => void
  onSubmit: (event: FormEvent<HTMLFormElement>) => void
  onClearQuery: () => void
  onBrowse: () => void
  /** Bộ lọc, đặt trong hàng điều khiển trước nút danh sách asset. */
  children: ReactNode
}

export function SearchForm({ query, queryLanguage, formError, isBusy, isBrowsing, inputRef, onQueryChange, onQueryLanguageChange, onSubmit, onClearQuery, onBrowse, children }: SearchFormProps) {
  return (
    <section id="search-panel" className="search-panel" aria-label="Tìm kiếm asset">
      <form id="asset-search" onSubmit={onSubmit} noValidate role="search">
        <label className="visually-hidden" htmlFor="asset-query">Bạn đang tìm asset nào?</label>
        <div className="search-field">
          <div className="input-wrap">
            <svg className="search-icon" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 5 5" /></svg>
            <input id="asset-query" ref={inputRef} name="query" type="search" autoComplete="off" value={query} onChange={(event) => onQueryChange(event.target.value)} placeholder="Ví dụ: ghế gỗ có lưng cong, đèn bàn màu xanh…" maxLength={1000} aria-invalid={Boolean(formError)} aria-describedby={formError ? 'query-error' : undefined} />
          </div>
          {query && <button className="clear-query" type="button" onClick={onClearQuery} aria-label="Xóa truy vấn"><span aria-hidden="true">×</span></button>}
          <button className="search-submit" type="submit" disabled={isBusy} aria-label={isBusy ? 'Đang tìm…' : 'Tìm kiếm'}>
            <svg className={isBusy ? 'search-spinner' : undefined} width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">{isBusy ? <path d="M20 12a8 8 0 1 1-8-8" /> : <path d="M5 12h14m-6-6 6 6-6 6" />}</svg>
          </button>
        </div>
        {formError && <p id="query-error" className="field-error" role="alert">{formError}</p>}
        <div className="search-controls-row">
          {isQueryLanguageEnabled() && (
            <label className="limit-label" htmlFor="query-language">
              <span className="visually-hidden">Ngôn ngữ mô tả</span>
              <select id="query-language" value={queryLanguage ?? ''} disabled={isBusy} onChange={(event) => onQueryLanguageChange(parseQueryLanguage(event.target.value))}>
                <option value="">Chưa chọn ngôn ngữ</option>
                <option value="vi">Tiếng Việt</option>
                <option value="en">Tiếng Anh</option>
              </select>
            </label>
          )}
          {children}
          <button
            type="button"
            className="browse-catalog-button"
            aria-pressed={isBrowsing}
            id="browse-catalog"
            disabled={isBusy}
            onClick={onBrowse}
          >
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" aria-hidden="true">
              <rect x="3" y="3" width="7" height="7" rx="1.5" />
              <rect x="14" y="3" width="7" height="7" rx="1.5" />
              <rect x="3" y="14" width="7" height="7" rx="1.5" />
              <rect x="14" y="14" width="7" height="7" rx="1.5" />
            </svg>
            <span>Danh sách asset</span>
          </button>
          <a className="image-search-link" href="#image-search">Tìm bằng ảnh</a>
        </div>
      </form>
    </section>
  )
}
