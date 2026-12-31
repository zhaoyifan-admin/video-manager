import {request} from '@/api'

export type CatalogBrand = 'popmart' | 'tntspace'

export interface CatalogStyle {
  id?: number
  seriesId?: number
  styleNo: number
  styleName: string
  styleEn: string
  weight: string
  isSecret: boolean
  artUrl: string
  referencePrice: number
}

export interface CatalogSeries {
  id: number
  brand: CatalogBrand
  seriesNo: number
  seriesKey: string
  title: string
  ipCategory: string
  generation: string
  isOnSale: boolean
  hasOfficialArt: boolean
  isIpPlaceholder: boolean
  coverArt: string
  coverOrigin: string
  sources: string[]
  releaseDate: string
  styleCount: number
  secretCount: number
  referencePrice: number
  boxPrice: number
  ownedCount: number
  ownedAmount: number
  progress: number
  isComplete: boolean
  styles: CatalogStyle[]
}

export interface CatalogCategory {
  name: string
  count: number
}

export interface CatalogSummary {
  brand: CatalogBrand
  brandLabel: string
  seriesCount: number
  styleCount: number
  secretCount: number
  officialArtSeries: number
  styleArtCount: number
  onSaleSeries: number
  ipCount: number
  ownedStyleCount: number
  ownedSeriesCount: number
  completeSeriesCount: number
  ownedReferenceValue: number
  ownedPricedCount: number
  ownedEstimatedCount: number
  wishlistCount: number
  progress: number
  categories: CatalogCategory[]
}

export interface CatalogSeriesQuery {
  brand: CatalogBrand
  page?: number
  pageSize?: number
  keyword?: string
  ip?: string
  onlySecret?: boolean
  onlySale?: boolean
  onlyArt?: boolean
  onlyOwned?: boolean
  onlyComplete?: boolean
  onlyUnfinished?: boolean
  onlyWishlist?: boolean
}

export interface CatalogSeriesResponse {
  items: CatalogSeries[]
  total: number
  page: number
  pageSize: number
  ownedStyleIds: number[]
  wishlistSeriesIds: number[]
  summary: CatalogSummary
}

export interface CatalogOwnershipResponse {
  brand: CatalogBrand
  ownedStyleIds: number[]
  summary: CatalogSummary
}

export interface CatalogWishlistResponse {
  brand: CatalogBrand
  wishlistSeriesIds: number[]
  summary: CatalogSummary
}

export interface CatalogStyleQuery {
  seriesId: number
  page?: number
  pageSize?: number
  keyword?: string
  onlySecret?: boolean
}

export interface CatalogPageResult<T> {
  items: T[]
  total: number
  page: number
  pageSize: number
}

const qs = <T extends object>(params: T): string => {
  const sp = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      sp.set(key, String(value))
    }
  })
  const text = sp.toString()
  return text ? `?${text}` : ''
}

export const getCatalogSummary = (brand: CatalogBrand): Promise<CatalogSummary> =>
  request<CatalogSummary>({url: `/catalog/summary${qs({brand})}`, method: 'GET'})

export const getCatalogSeries = (params: CatalogSeriesQuery): Promise<CatalogSeriesResponse> =>
  request<CatalogSeriesResponse>({url: `/catalog/series${qs(params)}`, method: 'GET'})

export const getCatalogSeriesDetail = (id: number): Promise<CatalogSeries> =>
  request<CatalogSeries>({url: `/catalog/series/${id}`, method: 'GET'})

export const createCatalogSeries = (data: Record<string, unknown>): Promise<{id: number}> =>
  request<{id: number}>({url: '/catalog/series', method: 'POST', data})

export const updateCatalogSeries = (id: number, data: Record<string, unknown>): Promise<{id: number}> =>
  request<{id: number}>({url: `/catalog/series/${id}`, method: 'PUT', data})

export const deleteCatalogSeries = (id: number): Promise<{id: number}> =>
  request<{id: number}>({url: `/catalog/series/${id}`, method: 'DELETE'})

export const listCatalogStyles = (params: CatalogStyleQuery): Promise<CatalogPageResult<CatalogStyle>> =>
  request<CatalogPageResult<CatalogStyle>>({url: `/catalog/styles${qs(params)}`, method: 'GET'})

export const createCatalogStyle = (data: Record<string, unknown>): Promise<Record<string, unknown>> =>
  request<Record<string, unknown>>({url: '/catalog/styles', method: 'POST', data})

export const updateCatalogStyle = (id: number, data: Record<string, unknown>): Promise<Record<string, unknown>> =>
  request<Record<string, unknown>>({url: `/catalog/styles/${id}`, method: 'PUT', data})

export const deleteCatalogStyle = (id: number): Promise<{id: number}> =>
  request<{id: number}>({url: `/catalog/styles/${id}`, method: 'DELETE'})

export const getCatalogOwnership = (brand: CatalogBrand): Promise<CatalogOwnershipResponse> =>
  request<CatalogOwnershipResponse>({url: `/catalog/ownership${qs({brand})}`, method: 'GET'})

export const setCatalogOwnership = (styleId: number, owned: boolean): Promise<CatalogOwnershipResponse> =>
  request<CatalogOwnershipResponse>({url: '/catalog/ownership', method: 'POST', data: {styleId, owned}})

export const setCatalogSeriesOwnership = (seriesId: number, owned: boolean): Promise<CatalogOwnershipResponse> =>
  request<CatalogOwnershipResponse>({url: '/catalog/ownership/batch', method: 'POST', data: {seriesId, owned}})

export const getCatalogWishlist = (brand: CatalogBrand): Promise<CatalogWishlistResponse> =>
  request<CatalogWishlistResponse>({url: `/catalog/wishlist${qs({brand})}`, method: 'GET'})

export const setCatalogWishlist = (seriesId: number, wishlisted: boolean): Promise<CatalogWishlistResponse> =>
  request<CatalogWishlistResponse>({url: '/catalog/wishlist', method: 'POST', data: {seriesId, wishlisted}})
