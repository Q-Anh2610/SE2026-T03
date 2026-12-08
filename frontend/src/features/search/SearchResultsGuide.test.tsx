import { render } from '@testing-library/react'
import { expect, it } from 'vitest'
import { SearchResultsGuide } from './SearchResultsGuide'
import { makeResponse } from '../../test/fixtures'

it('shows no guide for live results without scores', () => {
  const results = makeResponse().results.map((result) => ({ ...result, score: null }))
  expect(render(<SearchResultsGuide results={results} mock={false} />).container).toBeEmptyDOMElement()
})
