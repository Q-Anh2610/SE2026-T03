import { buildPaginationItems } from './pagination-items'

interface PaginationProps {
  page: number
  pages: number
  hasNext: boolean
  disabled?: boolean
  className?: string
  ariaLabel: string
  summary: string
  onPageChange: (nextPage: number) => void
}

export function Pagination({
  page,
  pages,
  hasNext,
  disabled = false,
  className,
  ariaLabel,
  summary,
  onPageChange,
}: PaginationProps) {
  const safeTotal = Math.max(1, pages)
  const items = buildPaginationItems(page, safeTotal)
  const hasControls = safeTotal > 1 || page > 1 || hasNext

  return (
    <nav className={className} aria-label={ariaLabel}>
      {hasControls && <div className="pagination-controls">
        <button
          type="button"
          className="pagination-nav"
          disabled={disabled || page <= 1}
          onClick={() => onPageChange(page - 1)}
        >
          Trang trước
        </button>
        <div className="pagination-pages">
          {items.map((item) => item.type === 'ellipsis' ? (
            <span className="pagination-ellipsis" key={item.key} aria-hidden="true">…</span>
          ) : (
            <button
              type="button"
              key={item.page}
              className="pagination-page"
              aria-label={`Trang ${item.page}`}
              aria-current={item.page === page ? 'page' : undefined}
              disabled={disabled || item.page === page}
              onClick={() => onPageChange(item.page)}
            >
              {item.page}
            </button>
          ))}
        </div>
        <button
          type="button"
          className="pagination-nav"
          disabled={disabled || !hasNext}
          onClick={() => onPageChange(page + 1)}
        >
          Trang sau
        </button>
      </div>}
      <span className="pagination-summary">{summary}</span>
    </nav>
  )
}
