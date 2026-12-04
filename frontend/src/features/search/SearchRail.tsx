import type { MouseEvent } from 'react'
import './SearchWorkbench.css'

interface SearchRailProps {
  current: 'text' | 'image' | 'browse'
  // Without handlers (outside the search page) these entries become links that open it.
  browse?: { disabled: boolean; onClick: () => void }
  onRefine?: (event: MouseEvent<HTMLAnchorElement>) => void
}

export function SearchRail({ current, browse, onRefine }: SearchRailProps) {
  const browseContent = <span>Duyệt thư viện</span>
  return (
    <aside className="search-rail" aria-label="Công cụ tìm kiếm">
      <nav className="rail-nav" aria-label="Phương thức tìm kiếm">
        <a href="#asset-query" aria-current={current === 'text' ? 'page' : undefined}><span>Mô tả bằng chữ</span></a>
        <a href="#image-search" aria-current={current === 'image' ? 'page' : undefined}><span>Tìm bằng ảnh</span></a>
        {browse
          ? <button type="button" disabled={browse.disabled} aria-pressed={current === 'browse'} onClick={browse.onClick}>{browseContent}</button>
          : <a href="?mode=browse">{browseContent}</a>}
      </nav>
      <a className="rail-refine" href={onRefine ? '#search-filters' : '?filters_open=1'} onClick={onRefine}>
        <span>Lọc thuộc tính</span>
        <strong>Danh mục, license,<br />định dạng và số mặt</strong>
      </a>
    </aside>
  )
}
