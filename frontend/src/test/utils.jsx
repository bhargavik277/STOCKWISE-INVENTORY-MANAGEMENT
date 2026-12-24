import { render } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { vi } from 'vitest'
import { AuthContext } from '../auth/authContext.js'
import ToastProvider from '../components/ui/ToastProvider.jsx'

export const adminUser = {
  id: 1,
  full_name: 'Asha Admin',
  email: 'admin@example.com',
  role: 'ADMIN',
  is_active: true,
  created_at: '2026-01-10T09:00:00Z',
}

export const staffUser = {
  id: 2,
  full_name: 'Ravi Staff',
  email: 'staff@example.com',
  role: 'STAFF',
  is_active: true,
  created_at: '2026-01-11T09:00:00Z',
}

export function makeAuth(user, overrides = {}) {
  return {
    status: user ? 'authenticated' : 'anonymous',
    user,
    isAdmin: user?.role === 'ADMIN',
    login: vi.fn(),
    logout: vi.fn(),
    ...overrides,
  }
}

// Render a page or component with auth context, toasts and a router.
export function renderWithProviders(
  ui,
  { user = staffUser, route = '/', auth = null } = {},
) {
  const value = auth ?? makeAuth(user)
  const view = render(
    <MemoryRouter initialEntries={[route]}>
      <AuthContext.Provider value={value}>
        <ToastProvider>{ui}</ToastProvider>
      </AuthContext.Provider>
    </MemoryRouter>,
  )
  return { ...view, auth: value }
}

export function setupUser() {
  return userEvent.setup()
}

// Build a Response-like object that matches what src/lib/api.js reads.
export function jsonResponse(body, status = 200, extraHeaders = {}) {
  const headers = Object.fromEntries(
    Object.entries(extraHeaders).map(([key, value]) => [
      key.toLowerCase(),
      String(value),
    ]),
  )
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: {
      get: (name) => {
        const key = name.toLowerCase()
        if (key === 'content-type') return 'application/json'
        return headers[key] ?? null
      },
    },
    json: async () => body,
  }
}

export function apiError(status, detail) {
  return jsonResponse({ detail }, status)
}

// Stub global fetch with a handler(url, options) that returns a response.
export function mockFetch(handler) {
  const fetchMock = vi.fn(async (url, options = {}) =>
    handler(String(url), options),
  )
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

// Return parsed URL info for a fetch call.
export function parseCall(url) {
  const parsed = new URL(String(url), 'http://localhost')
  return {
    pathname: parsed.pathname,
    params: parsed.searchParams,
  }
}

export function product(overrides = {}) {
  return {
    id: 10,
    name: 'Wireless Mouse',
    sku: 'EL-100',
    description: 'Compact mouse',
    category_id: 1,
    supplier_id: 1,
    unit_price: '499.00',
    quantity_on_hand: 12,
    reorder_level: 3,
    created_at: '2026-02-01T10:00:00Z',
    ...overrides,
  }
}
export function lowStockProduct() {
  return {
    id: 11,
    name: 'Low Tape',
    sku: 'LT-1',
    quantity_on_hand: 1,
    reorder_level: 5,
    category_name: 'Electronics',
  }
}


export function category(overrides = {}) {
  return {
    id: 1,
    name: 'Electronics',
    description: 'Devices and parts',
    created_at: '2026-02-01T10:00:00Z',
    ...overrides,
  }
}

export function supplier(overrides = {}) {
  return {
    id: 1,
    name: 'Acme Supply',
    contact_person: 'Jane Doe',
    email: 'sales@acme.example',
    phone: '+91 98765 43210',
    address: '1 Main Street',
    created_at: '2026-02-01T10:00:00Z',
    ...overrides,
  }
}

export function movement(overrides = {}) {
  return {
    id: 1,
    product_id: 10,
    product: { id: 10, name: 'Wireless Mouse', sku: 'EL-100' },
    movement_type: 'STOCK_IN',
    quantity: 5,
    reference_number: 'PO-1',
    notes: 'Received',
    created_by_user: { id: 1, full_name: 'Asha Admin' },
    created_at: '2026-02-01T10:00:00Z',
    ...overrides,
  }
}

export function paged(items, { page = 1, pageSize = 10, total, pages } = {}) {
  const totalCount = total ?? items.length
  return {
    items,
    total: totalCount,
    page,
    page_size: pageSize,
    pages: pages ?? Math.max(1, Math.ceil(totalCount / pageSize)),
  }
}
