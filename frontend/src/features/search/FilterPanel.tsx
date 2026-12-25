import type { RefObject } from 'react'
import type { FilterFormValues } from './contract'

const FILTER_FIELD_META = [
  ['category', 'Danh mục', 'VD: furniture, chair…'],
  ['format', 'Định dạng', 'VD: glb, obj, fbx…'],
  ['license', 'License', 'VD: CC-BY, CC0…'],
  ['face_count_min', 'Số mặt tối thiểu', 'VD: 500'],
  ['face_count_max', 'Số mặt tối đa', 'VD: 50000'],
] as const

interface FilterPanelProps {
  filters: FilterFormValues
  isBusy: boolean
  disclosureRef: RefObject<HTMLDetailsElement | null>
  onFieldChange: (key: keyof FilterFormValues, value: string) => void
  onReset: () => void
  onToggle: () => void
}

export function FilterPanel({ filters, isBusy, disclosureRef, onFieldChange, onReset, onToggle }: FilterPanelProps) {
  const activeFilterCount = Object.values(filters).filter((value) => value.trim() !== '').length

  return (
    <details className="search-filters" id="search-filters" ref={disclosureRef} onToggle={onToggle}>
      <summary>
        <svg className="filter-trigger-icon" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" aria-hidden="true">
          <path d="M3 5h18l-7 8.5V19l-4 2v-7.5L3 5Z" />
        </svg>
        Bộ lọc
        {activeFilterCount > 0 && (
          <span className="filter-count-badge" aria-label={`${activeFilterCount} bộ lọc đang nhập`}>
            {activeFilterCount}
          </span>
        )}
        <svg className="filter-chevron" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
          <path d="m6 9 6 6 6-6" />
        </svg>
      </summary>
      <div className="filter-panel">
        <div className="filter-panel-header">
          <strong>Lọc thuộc tính</strong>
          <p className="filter-scope-note">Kết quả phải thỏa tất cả điều kiện</p>
        </div>
        <div className="filter-fields">
          {FILTER_FIELD_META.map(([key, label, placeholder]) => (
            <div className="filter-field" key={key}>
              <label htmlFor={`filter-${key}`}>
                <span>{label}</span>
                <input
                  id={`filter-${key}`}
                  name={key}
                  autoComplete="off"
                  type={key.startsWith('face_count_') ? 'number' : 'text'}
                  min={0}
                  step={1}
                  placeholder={placeholder}
                  value={filters[key]}
                  aria-describedby={key === 'category' ? 'filter-category-help' : undefined}
                  onChange={(event) => onFieldChange(key, event.target.value)}
                />
              </label>
              {key === 'category' && <small className="filter-hint" id="filter-category-help">Tên danh mục phải khớp chính xác với dữ liệu, kể cả chữ hoa/thường.</small>}
            </div>
          ))}
        </div>
        <div className="filter-actions">
          <button type="submit" disabled={isBusy}>Áp dụng bộ lọc</button>
          <button type="button" disabled={isBusy} onClick={onReset}>Đặt lại bộ lọc</button>
        </div>
      </div>
    </details>
  )
}
