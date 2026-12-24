import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import StockMovements from '../pages/StockMovements.jsx'
import {
  adminUser,
  apiError,
  jsonResponse,
  mockFetch,
  movement,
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

const lowStockItem = product({
  id: 11,
  name: 'Low Tape',
  sku: 'LT-1',
  quantity_on_hand: 1,
  reorder_level: 5,
})

function stockHandler({ postHandler = null } = {}) {
  return async (url, options = {}) => {
    const { pathname } = parseCall(url)
    const method = options.method || 'GET'
    if (method === 'GET' && pathname === '/api/v1/products') {
      return jsonResponse(paged([product()], { pageSize: 100 }))
    }
    if (method === 'GET' && pathname === '/api/v1/stock/low-stock') {
      return jsonResponse(paged([lowStockItem], { pageSize: 5 }))
    }
    if (method === 'GET' && pathname === '/api/v1/stock/movements') {
      return jsonResponse(paged([movement()]))
    }
    if (method === 'POST' && pathname === '/api/v1/stock/in') {
      if (postHandler) return postHandler(url, options)
      return jsonResponse(movement({ quantity: 3 }), 201)
    }
    if (method === 'POST' && pathname === '/api/v1/stock/out') {
      if (postHandler) return postHandler(url, options)
      return jsonResponse(
        movement({ movement_type: 'STOCK_OUT', quantity: 2 }),
        201,
      )
    }
    return apiError(404, 'Not found')
  }
}

describe('StockMovements page', () => {
  it('renders low-stock items and movement history for STAFF with a read-only note', async () => {
    mockFetch(stockHandler())
    renderWithProviders(<StockMovements />, { user: staffUser })

    expect(
      await screen.findByRole('heading', { name: 'Stock operations' }),
    ).toBeInTheDocument()
    expect(await screen.findByText(/Low Tape/i)).toBeInTheDocument()
    expect(await screen.findByText(/PO-1/i, { selector: 'dd' })).toBeInTheDocument()
    expect(screen.getAllByText('Wireless Mouse').length).toBeGreaterThan(0)
    expect(screen.getAllByText('+5').length).toBeGreaterThan(0)
    expect(screen.getAllByText('Asha Admin').length).toBeGreaterThan(0)
    expect(
      screen.getByText(/Only administrators can record stock changes/),
    ).toBeInTheDocument()
    expect(
      screen.queryByRole('button', { name: 'Stock in' }),
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole('button', { name: 'Stock out' }),
    ).not.toBeInTheDocument()
  })

  it('shows ADMIN stock controls and opens the stock in dialog', async () => {
    const user = setupUser()
    mockFetch(stockHandler())
    renderWithProviders(<StockMovements />, { user: adminUser })

    const stockIn = await screen.findByRole('button', { name: 'Stock in' })
    expect(screen.getByRole('button', { name: 'Stock out' })).toBeInTheDocument()

    await user.click(stockIn)
    const dialog = await screen.findByRole('dialog', { name: 'Record stock in' })
    expect(dialog).toBeInTheDocument()
    expect(
      await within(dialog).findByRole('option', { name: /Wireless Mouse/ }),
    ).toBeInTheDocument()
  })

  it('sends movement-type and product filters to the API', async () => {
    const user = setupUser()
    const fetchMock = mockFetch(stockHandler())
    renderWithProviders(<StockMovements />, { user: staffUser })

    await screen.findByText('PO-1', { selector: 'dd' })
    await user.selectOptions(
      screen.getByLabelText('Filter by movement type'),
      'STOCK_OUT',
    )
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([url]) =>
          String(url).includes('movement_type=STOCK_OUT'),
        ),
      ).toBe(true),
    )

    await user.selectOptions(screen.getByLabelText('Filter by product'), '10')
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([url]) =>
          String(url).includes('product_id=10'),
        ),
      ).toBe(true),
    )
  })

  it('blocks a reversed date range and clears it with Clear dates', async () => {
    const user = setupUser()
    mockFetch(stockHandler())
    renderWithProviders(<StockMovements />, { user: staffUser })

    await screen.findByText('PO-1', { selector: 'dd' })
    fireEvent.change(screen.getByLabelText('From'), {
      target: { value: '2026-02-10' },
    })
    fireEvent.change(screen.getByLabelText('To'), {
      target: { value: '2026-02-01' },
    })

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent(
      'Start date must not be after end date. Adjust or clear the dates to load history.',
    )

    await user.click(within(alert).getByRole('button', { name: 'Clear dates' }))
    expect(await screen.findByText('PO-1', { selector: 'dd' })).toBeInTheDocument()
  })

  it('shows the insufficient-stock error from a 409 response', async () => {
    const user = setupUser()
    mockFetch(
      stockHandler({
        postHandler: () =>
          apiError(409, 'Insufficient stock for this product.'),
      }),
    )
    renderWithProviders(<StockMovements />, { user: adminUser })

    await user.click(await screen.findByRole('button', { name: 'Stock out' }))
    const dialog = await screen.findByRole('dialog', {
      name: 'Record stock out',
    })
    await within(dialog).findByRole('option', { name: /Wireless Mouse/ })
    await user.selectOptions(within(dialog).getByLabelText('Product'), '10')
    await user.type(within(dialog).getByLabelText('Quantity'), '5')
    await user.click(
      within(dialog).getByRole('button', { name: 'Record stock out' }),
    )

    expect(
      await within(dialog).findByText(
        'Insufficient stock for this product. Reduce the quantity or check the available stock.',
      ),
    ).toBeInTheDocument()
    expect(await screen.findByText('Stock out not recorded')).toBeInTheDocument()
  })

  it('prevents a duplicate submit while a stock request is in flight', async () => {
    const user = setupUser()
    let resolvePost
    const pending = new Promise((resolve) => {
      resolvePost = resolve
    })
    const fetchMock = mockFetch(
      stockHandler({
        postHandler: async () => {
          await pending
          return jsonResponse(movement({ quantity: 3 }), 201)
        },
      }),
    )
    renderWithProviders(<StockMovements />, { user: adminUser })

    await user.click(await screen.findByRole('button', { name: 'Stock in' }))
    const dialog = await screen.findByRole('dialog', { name: 'Record stock in' })
    await within(dialog).findByRole('option', { name: /Wireless Mouse/ })
    await user.selectOptions(within(dialog).getByLabelText('Product'), '10')
    await user.type(within(dialog).getByLabelText('Quantity'), '3')

    const form = dialog.querySelector('form')
    fireEvent.submit(form)
    fireEvent.submit(form)

    const postCalls = () =>
      fetchMock.mock.calls.filter(([url]) => String(url).endsWith('/stock/in'))
    expect(postCalls()).toHaveLength(1)

    resolvePost()
    expect(await screen.findByText('Stock in recorded')).toBeInTheDocument()
    expect(postCalls()).toHaveLength(1)
  })
})
