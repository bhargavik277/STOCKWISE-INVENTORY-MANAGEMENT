import { screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import Products from '../pages/Products.jsx'
import {
  adminUser,
  apiError,
  category,
  jsonResponse,
  mockFetch,
  paged,
  parseCall,
  product,
  renderWithProviders,
  setupUser,
  staffUser,
  supplier,
} from '../test/utils.jsx'

afterEach(() => {
  vi.unstubAllGlobals()
})

function productsHandler({ products = [product()], failFirst = false } = {}) {
  let listCalls = 0
  return (url, options = {}) => {
    const { pathname, params } = parseCall(url)
    const method = options.method || 'GET'
    if (method === 'GET' && pathname === '/api/v1/categories') {
      return jsonResponse([category()])
    }
    if (method === 'GET' && pathname === '/api/v1/suppliers') {
      return jsonResponse(paged([supplier()], { pageSize: 100 }))
    }
    if (method === 'GET' && pathname === '/api/v1/products') {
      listCalls += 1
      if (failFirst && listCalls === 1) {
        return apiError(500, 'Server error')
      }
      const search = params.get('search')
      if (search) {
        return jsonResponse(
          paged([product({ name: 'USB Hub', sku: 'USB-200' })]),
        )
      }
      return jsonResponse(paged(products))
    }
    if (method === 'POST' && pathname === '/api/v1/products') {
      return jsonResponse(product({ id: 99, name: 'New Item', sku: 'NEW-1' }), 201)
    }
    return apiError(404, 'Not found')
  }
}

describe('Products page', () => {
  it('renders the product list with lookups and stock status', async () => {
    mockFetch(productsHandler())
    renderWithProviders(<Products />, { user: staffUser })

    expect(await screen.findByText('Wireless Mouse')).toBeInTheDocument()
    expect(screen.getAllByText('EL-100').length).toBeGreaterThan(0)
    expect(screen.getAllByText('Electronics').length).toBeGreaterThan(0)
    expect(screen.getAllByText('Acme Supply').length).toBeGreaterThan(0)
    expect(screen.getAllByText('In stock').length).toBeGreaterThan(0)
    expect(screen.getByText(/Showing/)).toHaveTextContent('Showing 1–1 of 1 product')
  })

  it('keeps STAFF users read-only: no add button and no row actions menu', async () => {
    mockFetch(productsHandler())
    renderWithProviders(<Products />, { user: staffUser })

    await screen.findByText('Wireless Mouse')
    expect(
      screen.queryByRole('button', { name: 'Add product' }),
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole('button', { name: /Actions for/ }),
    ).not.toBeInTheDocument()
    expect(
      screen.getByRole('link', { name: 'View Wireless Mouse' }),
    ).toBeInTheDocument()
  })

  it('shows ADMIN add and edit/delete controls', async () => {
    const user = setupUser()
    mockFetch(productsHandler())
    renderWithProviders(<Products />, { user: adminUser })

    expect(
      await screen.findByRole('button', { name: 'Add product' }),
    ).toBeInTheDocument()

    await user.click(
      screen.getByRole('button', { name: 'Actions for Wireless Mouse' }),
    )
    expect(screen.getByRole('menuitem', { name: 'View details' })).toBeInTheDocument()
    expect(screen.getByRole('menuitem', { name: 'Edit product' })).toBeInTheDocument()
    expect(screen.getByRole('menuitem', { name: 'Delete product' })).toBeInTheDocument()

    await user.click(screen.getByRole('menuitem', { name: 'Edit product' }))
    const dialog = await screen.findByRole('dialog', { name: 'Edit product' })
    expect(within(dialog).getByLabelText('Product name')).toHaveValue(
      'Wireless Mouse',
    )
  })

  it('sends the search text to the API after the typing pause', async () => {
    const user = setupUser()
    const fetchMock = mockFetch(productsHandler())
    renderWithProviders(<Products />, { user: staffUser })

    await screen.findByText('Wireless Mouse')
    await user.type(
      screen.getByLabelText('Search products by name or SKU'),
      'usb',
    )

    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([url]) =>
          String(url).includes('/api/v1/products?page=1&page_size=10&search=usb'),
        ),
      ).toBe(true),
    )
    expect(await screen.findByText('USB Hub')).toBeInTheDocument()
  })

  it('filters by category', async () => {
    const user = setupUser()
    const fetchMock = mockFetch(productsHandler())
    renderWithProviders(<Products />, { user: staffUser })

    await screen.findByText('Wireless Mouse')
    await user.selectOptions(
      screen.getByLabelText('Filter by category'),
      '1',
    )

    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([url]) =>
          String(url).includes('category_id=1'),
        ),
      ).toBe(true),
    )
  })

  it('validates the create form and submits the expected payload', async () => {
    const user = setupUser()
    const fetchMock = mockFetch(productsHandler())
    renderWithProviders(<Products />, { user: adminUser })

    await user.click(
      await screen.findByRole('button', { name: 'Add product' }),
    )
    const dialog = await screen.findByRole('dialog', { name: 'Create product' })
    await user.click(
      within(dialog).getByRole('button', { name: 'Create product' }),
    )

    expect(within(dialog).getByText('Product name is required.')).toBeInTheDocument()
    expect(within(dialog).getByText('SKU is required.')).toBeInTheDocument()
    expect(
      fetchMock.mock.calls.some(([, options]) => options?.method === 'POST'),
    ).toBe(false)

    await user.type(within(dialog).getByLabelText('Product name'), '  New   Item ')
    await user.type(within(dialog).getByLabelText('SKU'), ' new-1 ')
    await user.click(
      within(dialog).getByRole('button', { name: 'Create product' }),
    )

    const postCall = fetchMock.mock.calls.find(
      ([url, options]) =>
        String(url).endsWith('/api/v1/products') && options?.method === 'POST',
    )
    expect(postCall).toBeTruthy()
    expect(JSON.parse(postCall[1].body)).toEqual({
      name: 'New Item',
      sku: 'NEW-1',
      description: null,
      category_id: null,
      supplier_id: null,
      unit_price: '0.00',
      reorder_level: 0,
    })
    expect(await screen.findByText('Product created')).toBeInTheDocument()
  })

  it('shows a 409 error from a duplicate SKU and keeps the dialog open', async () => {
    const user = setupUser()
    mockFetch((url, options = {}) => {
      const { pathname } = parseCall(url)
      if (pathname === '/api/v1/products' && options.method === 'POST') {
        return apiError(409, 'A product with this SKU already exists.')
      }
      return productsHandler()(url, options)
    })
    renderWithProviders(<Products />, { user: adminUser })

    await user.click(
      await screen.findByRole('button', { name: 'Add product' }),
    )
    const dialog = await screen.findByRole('dialog', { name: 'Create product' })
    await user.type(within(dialog).getByLabelText('Product name'), 'Duplicate')
    await user.type(within(dialog).getByLabelText('SKU'), 'EL-100')
    await user.click(
      within(dialog).getByRole('button', { name: 'Create product' }),
    )

    expect(
      await within(dialog).findByText(
        /A product with this SKU already exists\. Check the SKU and try a different one\./,
      ),
    ).toBeInTheDocument()
    expect(await screen.findByText('Product not created')).toBeInTheDocument()
    expect(screen.getByRole('dialog', { name: 'Create product' })).toBeInTheDocument()
  })

  it('shows an API error and reloads when Try again is clicked', async () => {
    const user = setupUser()
    mockFetch(productsHandler({ failFirst: true }))
    renderWithProviders(<Products />, { user: staffUser })

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent(
      'The server could not complete the request. Try again.',
    )

    await user.click(within(alert).getByRole('button', { name: 'Try again' }))
    expect(await screen.findByText('Wireless Mouse')).toBeInTheDocument()
  })
})
