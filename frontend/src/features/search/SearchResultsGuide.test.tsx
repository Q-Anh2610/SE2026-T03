import { render, screen } from '@testing-library/react'
import { expect, it } from 'vitest'
import { SearchResultsGuide } from './SearchResultsGuide'
import { makeResponse, makeRrfResponse } from '../../test/fixtures'

it('shows no guide for live results without scores', () => {
  const results = makeResponse().results.map((result) => ({ ...result, score: null }))
  expect(render(<SearchResultsGuide results={results} mock={false} />).container).toBeEmptyDOMElement()
})

it('explains an RRF score as a rank-fusion value, not cosine or a percentage', () => {
  render(<SearchResultsGuide results={makeRrfResponse().results} mock={false} />)
  const guide = screen.getByRole('complementary', { name: 'Cách đọc kết quả tìm kiếm' })
  expect(guide).toHaveTextContent('Điểm RRF')
  expect(guide).toHaveTextContent('không phải cosine')
  expect(guide).not.toHaveTextContent('Điểm cosine CLIP')
})
