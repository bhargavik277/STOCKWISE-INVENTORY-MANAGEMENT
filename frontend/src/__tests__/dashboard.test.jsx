import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import Analytics from '../pages/Analytics.jsx'
import Dashboard from '../pages/Dashboard.jsx'
import {
  apiError,
  jsonResponse,
  mockFetch,
  paged,
  parseCall,
  product,
  renderWithProviders,
  setupUser,
  staffUser,
} from '../test/utils.jsx'

afterEach(() => {
  vi.unstubAllGlobals()
})

const overview = {
  total_inventory_value: '1000.00',
  total_units_in_stock: 25,
  total_products: 4,
  total_categories: 2,
  total_suppliers: 1,
  low_stock_products: 1,
  out_of_stock_products: 0,
}

function dashboardHandler({ overviewFails = false } = {}) {
  return (url) => {
    const { pathname } = parseCall(url)
    if (pathname === '/api/v1/dashboard/overview') {
      if (overviewFails) return apiError(500, 'Server error')
      return jsonResponse(overview)
    }
    if (pathname === '/api/v1/dashboard/stock-movements') {
      return jsonResponse({
        start_date: '2026-02-01',
        end_date: '2026-02-28',
        items: [
          { date: '2026-02-01', stock_in: 5, stock_out: 2 },
          { date: '2026-02-02', stock_in: 0, stock_out: 1 },
        ],
      })
    }
    if (pathname === '/api/v1/dashboard/category-distribution') {
      return jsonResponse({
        items: [
          {
            category_name: 'Electronics',
            product_count: 2,
            total_units: 5,
            inventory_value: '1000.00',
          },
        ],
      })
    }
    if (pathname === '/api/v1/dashboard/low-stock') {
      return jsonResponse(
        paged(
          [
            product({
              id: 11,
              name: 'Low Tape',
              sku: 'LT-1',
              category_name: 'Electronics',
              quantity_on_hand: 1,
              reorder_level: 5,
            }),
          ],
          { pageSize: 10 },
        ),
      )
    }
    if (pathname === '/api/v1/dashboard/recent-activity') {
      return jsonResponse({
        items: [
          {
            id: 1,
            product_name: 'Wireless Mouse',
            sku: 'EL-100',
            movement_type: 'STOCK_IN',
            quantity: 5,
            reference_number: 'PO-1',
            created_by_user: { full_name: 'Asha Admin' },
            created_at: '2026-02-01T10:00:00Z',
          },
        ],
      })
    }
    return apiError(404, 'Not found')
  }
}

describe('Dashboard page', () => {
  it('shows a loading state while the overview request is pending', () => {
    mockFetch(() => new Promise(() => {}))
    const { container } = renderWithProviders(<Dashboard />, {
      user: staffUser,
    })

    const loading = container.querySelector('[aria-label="Loading dashboard"]')
    expect(loading).not.toBeNull()
    expect(loading).toHaveAttribute('aria-busy', 'true')
  })

  it('renders summary metrics, charts, low stock and recent activity from API data', async () => {
    mockFetch(dashboardHandler())
    renderWithProviders(<Dashboard />, { user: staffUser })

    expect(
      await screen.findByRole('heading', { name: 'Inventory overview' }),
    ).toBeInTheDocument()
    expect(screen.getByText('Units in stock')).toBeInTheDocument()
    expect(screen.getByText('Total products')).toBeInTheDocument()
    expect(await screen.findByText('Low Tape')).toBeInTheDocument()
    expect(await screen.findByText('Wireless Mouse')).toBeInTheDocument()
    expect(screen.getAllByText('Asha Admin').length).toBeGreaterThan(0)
    expect(
      screen.getByText(/API range: 2026-02-01 to 2026-02-28 \(2 days\)/),
    ).toBeInTheDocument()

    expect(
      await screen.findByText('Stock movement trends'),
    ).toBeInTheDocument()
    expect(
      await screen.findByText('Category distribution'),
    ).toBeInTheDocument()
  })

  it('shows the overview error state', async () => {
    mockFetch(dashboardHandler({ overviewFails: true }))
    renderWithProviders(<Dashboard />, { user: staffUser })

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('Server error')
  })

  it('applies a date range to the stock movement request', async () => {
    const user = setupUser()
    const fetchMock = mockFetch(dashboardHandler())
    renderWithProviders(<Dashboard />, { user: staffUser })

    await screen.findByRole('heading', { name: 'Inventory overview' })
    fireEvent.change(screen.getByLabelText('From'), {
      target: { value: '2026-02-01' },
    })
    fireEvent.change(screen.getByLabelText('To'), {
      target: { value: '2026-02-10' },
    })
    await user.click(screen.getByRole('button', { name: 'Apply' }))

    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([url]) =>
          String(url).includes(
            '/api/v1/dashboard/stock-movements?start_date=2026-02-01&end_date=2026-02-10',
          ),
        ),
      ).toBe(true),
    )
  })
})

describe('Analytics page', () => {
  it('renders KPI values and charts from API data', async () => {
    mockFetch(dashboardHandler())
    renderWithProviders(<Analytics />, { user: staffUser })

    expect(
      await screen.findByRole('heading', { name: 'Inventory analytics' }),
    ).toBeInTheDocument()
    expect(screen.getByText('Inventory value')).toBeInTheDocument()
    expect(screen.getByText('Out of stock')).toBeInTheDocument()
    expect(await screen.findByText('Low Tape')).toBeInTheDocument()
    expect(
      await screen.findByRole('img', { name: /Daily stock movement chart/ }),
    ).toBeInTheDocument()
    expect(
      await screen.findByRole('img', {
        name: /Inventory value by category/,
      }),
    ).toBeInTheDocument()
  })

  it('shows the overview error state', async () => {
    mockFetch(dashboardHandler({ overviewFails: true }))
    renderWithProviders(<Analytics />, { user: staffUser })

    expect(await screen.findByRole('alert')).toHaveTextContent('Server error')
  })
})
