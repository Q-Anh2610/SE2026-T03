import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { Pagination } from './Pagination'
import { buildPaginationItems } from './pagination-items'

describe('buildPaginationItems', () => {
  it('returns all pages when total pages is 7 or fewer', () => {
    expect(buildPaginationItems(1, 1)).toEqual([{ type: 'page', page: 1 }])
    expect(buildPaginationItems(2, 6)).toEqual([
      { type: 'page', page: 1 },
      { type: 'page', page: 2 },
      { type: 'page', page: 3 },
      { type: 'page', page: 4 },
      { type: 'page', page: 5 },
      { type: 'page', page: 6 },
    ])
  })

  it('returns 1 2 3 4 5 ... last when on early pages', () => {
    expect(buildPaginationItems(1, 10)).toEqual([
      { type: 'page', page: 1 },
      { type: 'page', page: 2 },
      { type: 'page', page: 3 },
      { type: 'page', page: 4 },
      { type: 'page', page: 5 },
      { type: 'ellipsis', key: 'end' },
      { type: 'page', page: 10 },
    ])
  })

  it('returns 1 ... window ... last when in middle pages', () => {
    expect(buildPaginationItems(6, 12)).toEqual([
      { type: 'page', page: 1 },
      { type: 'ellipsis', key: 'start' },
      { type: 'page', page: 5 },
      { type: 'page', page: 6 },
      { type: 'page', page: 7 },
      { type: 'ellipsis', key: 'end' },
      { type: 'page', page: 12 },
    ])
  })

  it('returns 1 ... trailing pages when near the end', () => {
    expect(buildPaginationItems(10, 10)).toEqual([
      { type: 'page', page: 1 },
      { type: 'ellipsis', key: 'start' },
      { type: 'page', page: 6 },
      { type: 'page', page: 7 },
      { type: 'page', page: 8 },
      { type: 'page', page: 9 },
      { type: 'page', page: 10 },
    ])
  })
})

describe('Pagination', () => {
  it('renders previous, page numbers, ellipsis, last page, next and triggers onPageChange', async () => {
    const user = userEvent.setup()
    const onPageChange = vi.fn()

    render(
      <Pagination
        ariaLabel="Phân trang kết quả"
        page={1}
        pages={10}
        hasNext={true}
        summary="Trang 1 / 10 · 120 kết quả"
        onPageChange={onPageChange}
      />,
    )

    expect(screen.getByRole('button', { name: 'Trang trước' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Trang 1' })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('button', { name: 'Trang 2' })).toBeEnabled()
    expect(screen.getByRole('button', { name: 'Trang 3' })).toBeEnabled()
    expect(screen.getByText('…')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Trang 10' })).toBeEnabled()

    await user.click(screen.getByRole('button', { name: 'Trang 10' }))
    expect(onPageChange).toHaveBeenCalledWith(10)

    await user.click(screen.getByRole('button', { name: 'Trang sau' }))
    expect(onPageChange).toHaveBeenCalledWith(2)
  })

  it('shows only the summary when there is a single page', () => {
    render(<Pagination ariaLabel="Phân trang kết quả" page={1} pages={1} hasNext={false} summary="Trang 1 / 1 · 2 kết quả" onPageChange={vi.fn()} />)
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
    expect(screen.getByText('Trang 1 / 1 · 2 kết quả')).toBeInTheDocument()
  })
})
