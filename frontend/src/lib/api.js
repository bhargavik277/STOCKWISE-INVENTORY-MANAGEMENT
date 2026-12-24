// Central place for API calls so every page talks to the backend the same way.
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1'

// In production the API docs are disabled, so the default is empty and the
// link is hidden unless VITE_API_DOCS_URL is set explicitly.
export const API_DOCS_URL =
  import.meta.env.VITE_API_DOCS_URL ||
  (import.meta.env.DEV ? 'http://127.0.0.1:8001/docs' : '')

const TOKEN_STORAGE_KEY = 'stockwise.access_token'

export class ApiError extends Error {
  constructor(message, status = 0, retryAfter = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.retryAfter = retryAfter
  }
}

export function getStoredToken() {
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY)
  } catch {
    return null
  }
}

export function setStoredToken(token) {
  try {
    window.localStorage.setItem(TOKEN_STORAGE_KEY, token)
  } catch {
    // Storage can be blocked in private mode. The in-memory login still works.
  }
}

export function clearStoredToken() {
  try {
    window.localStorage.removeItem(TOKEN_STORAGE_KEY)
  } catch {
    // Nothing to clear when storage is blocked.
  }
}

function defaultMessage(status) {
  if (status === 401) return 'Could not validate credentials.'
  if (status === 403) return 'You do not have permission to do this.'
  if (status === 404) return 'The requested item was not found.'
  if (status === 422) return 'Some request values are not valid.'
  if (status === 429) return 'Too many attempts. Please wait and try again.'
  if (status >= 500) return 'The server could not complete the request.'
  return `Request failed with status ${status}.`
}

function detailMessage(detail) {
  if (typeof detail === 'string' && detail.trim()) return detail
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => (typeof item?.msg === 'string' ? item.msg : ''))
      .filter(Boolean)
    if (messages.length) return messages.join(' ')
  }
  return null
}

export async function apiRequest(path, options = {}) {
  const { skipAuth = false, ...fetchOptions } = options
  const headers = {
    Accept: 'application/json',
    ...(fetchOptions.headers || {}),
  }

  if (fetchOptions.body && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json'
  }

  if (!skipAuth) {
    const token = getStoredToken()
    if (token) {
      headers.Authorization = `Bearer ${token}`
    }
  }

  let response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...fetchOptions,
      headers,
    })
  } catch (error) {
    if (error?.name === 'AbortError') throw error
    throw new ApiError(
      'Cannot reach the server. Check that the backend is running.',
      0,
    )
  }

  let payload = null
  if (response.status !== 204) {
    const contentType = response.headers.get('content-type') || ''
    if (contentType.includes('application/json')) {
      try {
        payload = await response.json()
      } catch {
        payload = null
      }
    }
  }

  if (!response.ok) {
    const message =
      detailMessage(payload?.detail) || defaultMessage(response.status)
    const retryAfterHeader = response.headers.get('retry-after')
    const retryAfterValue = retryAfterHeader ? Number(retryAfterHeader) : null
    const retryAfter = Number.isFinite(retryAfterValue)
      ? retryAfterValue
      : null
    if (response.status === 401 && !skipAuth) {
      window.dispatchEvent(new Event('stockwise:unauthorized'))
    }
    throw new ApiError(message, response.status, retryAfter)
  }

  return payload
}

export function getApiErrorMessage(error, fallback = 'Request failed.') {
  if (!error) return fallback
  if (error.status === 401) {
    return 'Your session has ended. Sign in again.'
  }
  if (error.status === 403) {
    return 'You do not have permission to view this data.'
  }
  if (error.status === 429) {
    const seconds = Number(error.retryAfter)
    if (Number.isFinite(seconds) && seconds > 0) {
      const rounded = Math.ceil(seconds)
      const unit = rounded === 1 ? 'second' : 'seconds'
      return `Too many attempts. Try again in ${rounded} ${unit}.`
    }
    return 'Too many attempts. Please wait and try again.'
  }
  if (error.status === 422) {
    return error.message || 'Some request values are not valid.'
  }
  if (error.status >= 500) {
    return 'The server could not complete the request. Try again.'
  }
  if (error.status === 0) {
    return 'Cannot reach the server. Check that the backend is running.'
  }
  return error.message || fallback
}

function buildQuery(params) {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== '') {
      query.set(key, String(value))
    }
  }
  const text = query.toString()
  return text ? `?${text}` : ''
}

export function getHealth() {
  return apiRequest('/health')
}

export function loginRequest(email, password) {
  return apiRequest('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
    skipAuth: true,
  })
}

export function getMe(options = {}) {
  return apiRequest('/auth/me', options)
}

export function getDashboardOverview(options = {}) {
  return apiRequest('/dashboard/overview', options)
}

export function getDashboardStockMovements(
  { startDate, endDate, ...options } = {},
) {
  const query = buildQuery({ start_date: startDate, end_date: endDate })
  return apiRequest(`/dashboard/stock-movements${query}`, options)
}

export function getDashboardCategoryDistribution(options = {}) {
  return apiRequest('/dashboard/category-distribution', options)
}

export function getDashboardLowStock(
  { page = 1, pageSize = 20, ...options } = {},
) {
  const query = buildQuery({ page, page_size: pageSize })
  return apiRequest(`/dashboard/low-stock${query}`, options)
}

export function getDashboardRecentActivity({ limit = 10, ...options } = {}) {
  const query = buildQuery({ limit })
  return apiRequest(`/dashboard/recent-activity${query}`, options)
}

export function getProducts(
  { page = 1, pageSize = 10, search, categoryId, ...options } = {},
) {
  const query = buildQuery({
    page,
    page_size: pageSize,
    search,
    category_id: categoryId,
  })
  return apiRequest(`/products${query}`, options)
}

export function getProduct(productId, options = {}) {
  return apiRequest(`/products/${productId}`, options)
}

export function createProduct(payload, options = {}) {
  return apiRequest('/products', {
    method: 'POST',
    body: JSON.stringify(payload),
    ...options,
  })
}

export function updateProduct(productId, payload, options = {}) {
  return apiRequest(`/products/${productId}`, {
    method: 'PUT',
    body: JSON.stringify(payload),
    ...options,
  })
}

export function deleteProduct(productId, options = {}) {
  return apiRequest(`/products/${productId}`, {
    method: 'DELETE',
    ...options,
  })
}

export function getCategories(options = {}) {
  return apiRequest('/categories', options)
}

export function getCategory(categoryId, options = {}) {
  return apiRequest(`/categories/${categoryId}`, options)
}

export function createCategory(payload, options = {}) {
  return apiRequest('/categories', {
    method: 'POST',
    body: JSON.stringify(payload),
    ...options,
  })
}

export function updateCategory(categoryId, payload, options = {}) {
  return apiRequest(`/categories/${categoryId}`, {
    method: 'PUT',
    body: JSON.stringify(payload),
    ...options,
  })
}

export function deleteCategory(categoryId, options = {}) {
  return apiRequest(`/categories/${categoryId}`, {
    method: 'DELETE',
    ...options,
  })
}

export function getSuppliers(
  { page = 1, pageSize = 100, search, ...options } = {},
) {
  const query = buildQuery({ page, page_size: pageSize, search })
  return apiRequest(`/suppliers${query}`, options)
}

export function getSupplier(supplierId, options = {}) {
  return apiRequest(`/suppliers/${supplierId}`, options)
}

export function createSupplier(payload, options = {}) {
  return apiRequest('/suppliers', {
    method: 'POST',
    body: JSON.stringify(payload),
    ...options,
  })
}

export function updateSupplier(supplierId, payload, options = {}) {
  return apiRequest(`/suppliers/${supplierId}`, {
    method: 'PUT',
    body: JSON.stringify(payload),
    ...options,
  })
}

export function deleteSupplier(supplierId, options = {}) {
  return apiRequest(`/suppliers/${supplierId}`, {
    method: 'DELETE',
    ...options,
  })
}

export function getStockMovements(
  {
    page = 1,
    pageSize = 10,
    productId,
    movementType,
    startDate,
    endDate,
    ...options
  } = {},
) {
  const query = buildQuery({
    page,
    page_size: pageSize,
    product_id: productId,
    movement_type: movementType,
    start_date: startDate,
    end_date: endDate,
  })
  return apiRequest(`/stock/movements${query}`, options)
}

export function getLowStock({ page = 1, pageSize = 5, ...options } = {}) {
  const query = buildQuery({ page, page_size: pageSize })
  return apiRequest(`/stock/low-stock${query}`, options)
}

export function stockIn(payload, options = {}) {
  return apiRequest('/stock/in', {
    method: 'POST',
    body: JSON.stringify(payload),
    ...options,
  })
}

export function stockOut(payload, options = {}) {
  return apiRequest('/stock/out', {
    method: 'POST',
    body: JSON.stringify(payload),
    ...options,
  })
}

export function getUsers(
  { page = 1, pageSize = 10, search, role, isActive, ...options } = {},
) {
  const query = buildQuery({
    page,
    page_size: pageSize,
    search,
    role,
    is_active: isActive,
  })
  return apiRequest(`/users${query}`, options)
}

export function createUser(payload, options = {}) {
  return apiRequest('/users', {
    method: 'POST',
    body: JSON.stringify(payload),
    ...options,
  })
}

export function updateUser(userId, payload, options = {}) {
  return apiRequest(`/users/${userId}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
    ...options,
  })
}

export function updateUserStatus(userId, isActive, options = {}) {
  return apiRequest(`/users/${userId}/status`, {
    method: 'PATCH',
    body: JSON.stringify({ is_active: isActive }),
    ...options,
  })
}

export function updateUserRole(userId, role, options = {}) {
  return apiRequest(`/users/${userId}/role`, {
    method: 'PATCH',
    body: JSON.stringify({ role }),
    ...options,
  })
}
