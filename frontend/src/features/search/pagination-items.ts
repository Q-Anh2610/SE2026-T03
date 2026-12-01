export type PaginationItem =
  | { type: 'page'; page: number }
  | { type: 'ellipsis'; key: string }

/** Build compact page numbers with leading/trailing anchors: 1 2 3 ... last. */
export function buildPaginationItems(currentPage: number, totalPages: number): PaginationItem[] {
  const safeTotal = Math.max(1, totalPages)
  const safeCurrent = Math.min(Math.max(1, currentPage), safeTotal)

  if (safeTotal <= 5) {
    return Array.from({ length: safeTotal }, (_, index) => ({ type: 'page', page: index + 1 }))
  }

  if (safeCurrent <= 3) {
    const end = safeCurrent === 3 ? 4 : 3
    return [
      ...Array.from({ length: end }, (_, index) => ({ type: 'page' as const, page: index + 1 })),
      { type: 'ellipsis', key: 'end' },
      { type: 'page', page: safeTotal },
    ]
  }

  if (safeCurrent >= safeTotal - 2) {
    const start = safeCurrent === safeTotal - 2 ? safeTotal - 3 : safeTotal - 2
    return [
      { type: 'page', page: 1 },
      { type: 'ellipsis', key: 'start' },
      ...Array.from({ length: safeTotal - start + 1 }, (_, index) => ({
        type: 'page' as const,
        page: start + index,
      })),
    ]
  }

  return [
    { type: 'page', page: 1 },
    { type: 'ellipsis', key: 'start' },
    { type: 'page', page: safeCurrent - 1 },
    { type: 'page', page: safeCurrent },
    { type: 'page', page: safeCurrent + 1 },
    { type: 'ellipsis', key: 'end' },
    { type: 'page', page: safeTotal },
  ]
}
