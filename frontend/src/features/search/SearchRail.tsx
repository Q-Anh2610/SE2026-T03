import type { MouseEvent } from 'react'
import './SearchWorkbench.css'

interface SearchRailProps {
  current: 'text' | 'image' | 'browse'
  // Without handlers (outside the search page) these entries become links that open it.
  browse?: { disabled: boolean; onClick: () => void }
  onRefine?: (event: MouseEvent<HTMLAnchorElement>) => void
}

export function SearchRail({ current, browse, onRefine }: SearchRailProps) {
  const browseContent = <><span className="rail-number">03</span><span>Duyệt thư viện</span><span className="rail-arrow" aria-hidden="true">↗</span></>
  return (
    <aside className="search-rail" aria-label="Công cụ tìm kiếm">
      <p className="rail-overline"><span aria-hidden="true" /> CÔNG CỤ TÌM KIẾM</p>
      <p className="rail-title">Không gian<br />tìm kiếm</p>
      <p className="rail-description">Tìm asset theo mô tả, hình tham chiếu hoặc thuộc tính.</p>
      <nav className="rail-nav" aria-label="Phương thức tìm kiếm">
        <p>PHƯƠNG THỨC</p>
        <a href="#asset-query" aria-current={current === 'text' ? 'page' : undefined}><span className="rail-number">01</span><span>Mô tả bằng chữ</span><span className="rail-arrow" aria-hidden="true">↗</span></a>
        <a href="#image-search" aria-current={current === 'image' ? 'page' : undefined}><span className="rail-number">02</span><span>Tìm bằng ảnh</span><span className="rail-arrow" aria-hidden="true">↗</span></a>
        {browse
          ? <button type="button" disabled={browse.disabled} aria-pressed={current === 'browse'} onClick={browse.onClick}>{browseContent}</button>
          : <a href="?mode=browse">{browseContent}</a>}
      </nav>
      <a className="rail-refine" href={onRefine ? '#search-filters' : '?filters_open=1'} onClick={onRefine}>
        <span>LỌC THUỘC TÍNH</span>
        <strong>Danh mục, license,<br />định dạng và số mặt</strong>
        <span className="rail-refine-arrow" aria-hidden="true">↗</span>
      </a>
      <div className="rail-footer"><span aria-hidden="true">3D</span><span>THƯ VIỆN ASSET</span></div>
    </aside>
  )
}
