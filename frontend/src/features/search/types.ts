export interface AssetFilters {
  category?: string | null
  license?: string | null
  format?: string | null
  face_count_min?: number | null
  face_count_max?: number | null
}

export interface SearchRequest {
  query: string
  filters: AssetFilters
  page?: number
  limit: number
}

export interface AssetMetadata {
  asset_id: string
  name: string
  description: string | null
  category: string | null
  tags: string[]
  formats: string[]
  face_count: number | null
  thumbnail_url: string | null
  source: string
  source_url: string | null
  author: string | null
  license: string | null
}

/** Đóng góp 1/(k+hạng) của một nguồn vào điểm RRF (contract A3, #215). */
export interface SourceContribution {
  source: string
  rank: number
  contribution: number
}

export interface SearchResult {
  rank: number
  asset: AssetMetadata
  retrieval_sources: string[]
  explanation: string
  score: number | null
  score_type?: 'cosine' | 'rrf'
  contributions?: SourceContribution[]
}

export interface Pagination {
  page: number
  limit: number
  total: number
  pages: number
  has_next: boolean
}

interface SearchResponseBase {
  pagination: Pagination
  query_id: string
  search_event_id: string
  query: string
  results: SearchResult[]
}

interface SearchVersions {
  model_version: string
  index_version: string
  config_version: string
}

export interface MockSearchResponse extends SearchResponseBase {
  mock: true
  versions: SearchVersions
}

export interface LiveSearchResponse extends SearchResponseBase {
  mock: false
  versions: SearchVersions & { dataset_snapshot: string }
}

export type SearchResponse = MockSearchResponse | LiveSearchResponse

export interface AssetListQuery {
  filters: AssetFilters
  page?: number
  limit: number
}

export interface AssetListResponse {
  items: AssetMetadata[]
  pagination: Pagination
  mock?: boolean
}

export interface AssetDetailResponse {
  asset: AssetMetadata
  mock?: boolean
}

export type MockScenario = 'success' | 'empty' | 'error'

export interface SearchClient {
  search(request: SearchRequest, signal: AbortSignal): Promise<SearchResponse>
}

export interface AssetClient {
  listAssets(query: AssetListQuery, signal: AbortSignal): Promise<AssetListResponse>
  getAsset(assetId: string, signal: AbortSignal): Promise<AssetDetailResponse>
}
