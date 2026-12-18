import type { SearchResult } from './types'

export function SearchResultsGuide({ results, mock }: { results: SearchResult[]; mock: boolean }) {
  if (results.length === 0) return null

  const hasScore = results.some((result) => result.score !== null)
  if (!mock && !hasScore) return null

  return (
    <aside className="search-results-guide" aria-label="Cách đọc kết quả tìm kiếm">
      {mock ? (
        <p><strong>Kết quả minh họa.</strong> Feedback chỉ lưu tạm trong bộ nhớ, không dùng làm nhãn benchmark.</p>
      ) : results.some((result) => result.score_type === 'rrf') ? (
        <p><strong>Điểm RRF:</strong> tổng 1/(20 + hạng) của asset trong từng nguồn (CLIP, E5); chỉ dùng để xếp hạng, không phải cosine, xác suất hay phần trăm tương đồng.</p>
      ) : (
        <p><strong>Điểm cosine CLIP:</strong> nằm trong −1 đến 1; điểm cao hơn biểu thị độ tương đồng cao hơn, không phải xác suất.</p>
      )}
    </aside>
  )
}
