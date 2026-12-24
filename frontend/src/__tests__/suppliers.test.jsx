import { screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import Suppliers from '../pages/Suppliers.jsx'
import {
  adminUser,
  apiError,
  jsonResponse,
  mockFetch,
  paged,
  parseCall,
  renderWithProviders,
  setupUser,
  staffUser,
  supplier,
} from '../test/utils.jsx'

afterEach(() => {
  vi.unstubAllGlobals()
})

const suppliers = [
  supplier(),
  supplier({
    id: 2,
    name: 'Beta Traders',
    contact_person: null,
    email: null,
    phone: null,
    address: null,
  }),
]

function suppliersHandler({
  items = suppliers,
  total = items.length,
  pages = 1,
  failFirst = false,
} = {}) {
  let listCalls = 0
  return (url, options = {}) => {
    const { pathname, params } = parseCall(url)
    const method = options.method || 'GET'
    if (method === 'GET' && pathname === '/api/v1/suppliers') {
      listCalls += 1
      if (failFirst && listCalls === 1) return apiError(500, 'Server error')
      const page = Number(params.get('page') || 1)
      const search = params.get('search')
      if (search) {
        return jsonResponse(
          paged([supplier({ name: 'Acme Supply' })], {
            total: 1,
            page: 1,
            pageSize: 10,
          }),
        )
      }
      return jsonResponse(
        paged(items, { page, total, pages, pageSize: 10 }),
      )
    }
    if (method === 'POST' && pathname === '/api/v1/suppliers') {
      return jsonResponse(supplier({ id: 3, name: 'New Supplier' }), 201)
    }
    return apiError(404, 'Not found')
  }
}

describe('Suppliers page', () => {
  it('renders suppliers for STAFF users without admin controls', async () => {
    mockFetch(suppliersHandler())
    renderWithProviders(<Suppliers />, { user: staffUser })

    expect(await screen.findByText('Acme Supply')).toBeInTheDocument()
    expect(screen.getByText('Beta Traders')).toBeInTheDocument()
    expect(screen.getAllByText('Not provided').length).toBeGreaterThan(0)
    expect(
      screen.queryByRole('button', { name: 'Add supplier' }),
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole('button', { name: 'Actions for Acme Supply' }),
    ).not.toBeInTheDocument()
  })

  it('shows ADMIN create, edit and delete controls', async () => {
    const user = setupUser()
    mockFetch(suppliersHandler())
    renderWithProviders(<Suppliers />, { user: adminUser })

    expect(
      await screen.findByRole('button', { name: 'Add supplier' }),
    ).toBeInTheDocument()

    await user.click(
      screen.getByRole('button', { name: 'Actions for Acme Supply' }),
    )
    expect(screen.getByRole('menuitem', { name: 'Edit supplier' })).toBeInTheDocument()
    expect(screen.getByRole('menuitem', { name: 'Delete supplier' })).toBeInTheDocument()
    await user.click(screen.getByRole('menuitem', { name: 'Edit supplier' }))
    expect(
      await screen.findByRole('dialog', { name: 'Edit supplier' }),
    ).toBeInTheDocument()
  })

  it('sends the search text to the API after the typing pause', async () => {
    const user = setupUser()
    const fetchMock = mockFetch(suppliersHandler())
    renderWithProviders(<Suppliers />, { user: staffUser })

    await screen.findByText('Acme Supply')
    await user.type(
      screen.getByLabelText('Search suppliers by name'),
      'acme',
    )

    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([url]) =>
          String(url).includes('/api/v1/suppliers?page=1&page_size=10&search=acme'),
        ),
      ).toBe(true),
    )
    expect(
      await screen.findByText(
        (_, element) =>
          element?.tagName === 'P' &&
          element.textContent.replace(/\s+/g, ' ').trim() ===
            '1 supplier matches',
      ),
    ).toBeInTheDocument()
  })

  it('paginates suppliers with Previous and Next', async () => {
    const user = setupUser()
    const firstPage = Array.from({ length: 10 }, (_, index) =>
      supplier({ id: index + 1, name: `Supplier ${index + 1}` }),
    )
    const secondPage = Array.from({ length: 5 }, (_, index) =>
      supplier({ id: index + 11, name: `Supplier ${index + 11}` }),
    )
    const fetchMock = mockFetch((url, _options = {}) => {
      const { pathname, params } = parseCall(url)
      if (pathname === '/api/v1/suppliers') {
        const page = Number(params.get('page') || 1)
        return jsonResponse(
          paged(page === 1 ? firstPage : secondPage, {
            page,
            total: 15,
            pages: 2,
            pageSize: 10,
          }),
        )
      }
      return apiError(404, 'Not found')
    })
    renderWithProviders(<Suppliers />, { user: staffUser })

    expect(await screen.findByText('Supplier 1')).toBeInTheDocument()
    expect(screen.getByText('Page 1 of 2')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Previous page' })).toBeDisabled()

    await user.click(screen.getByRole('button', { name: 'Next page' }))

    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([url]) =>
          String(url).includes('/api/v1/suppliers?page=2&page_size=10'),
        ),
      ).toBe(true),
    )
    expect(await screen.findByText('Supplier 11')).toBeInTheDocument()
    expect(screen.getByText('Page 2 of 2')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Next page' })).toBeDisabled()
  })

  it('validates the create form and submits a new supplier', async () => {
    const user = setupUser()
    const fetchMock = mockFetch(suppliersHandler())
    renderWithProviders(<Suppliers />, { user: adminUser })

    await user.click(
      await screen.findByRole('button', { name: 'Add supplier' }),
    )
    const dialog = await screen.findByRole('dialog', { name: 'Create supplier' })
    await user.click(
      within(dialog).getByRole('button', { name: 'Create supplier' }),
    )
    expect(
      within(dialog).getByText('Supplier name is required.'),
    ).toBeInTheDocument()

    await user.type(
      within(dialog).getByLabelText('Supplier name'),
      '  New   Supplier ',
    )
    await user.type(
      within(dialog).getByLabelText(/Email/),
      'Sales@NewSupplier.example',
    )
    await user.click(
      within(dialog).getByRole('button', { name: 'Create supplier' }),
    )

    const postCall = fetchMock.mock.calls.find(
      ([url, options]) =>
        String(url).endsWith('/api/v1/suppliers') &&
        options?.method === 'POST',
    )
    expect(JSON.parse(postCall[1].body)).toMatchObject({
      name: 'New Supplier',
      email: 'sales@newsupplier.example',
    })
    expect(await screen.findByText('Supplier created')).toBeInTheDocument()
  })

  it('shows a duplicate-name 409 error from the API', async () => {
    const user = setupUser()
    mockFetch((url, options = {}) => {
      const { pathname } = parseCall(url)
      if (pathname === '/api/v1/suppliers' && options.method === 'POST') {
        return apiError(409, 'A supplier with this name already exists.')
      }
      return suppliersHandler()(url, options)
    })
    renderWithProviders(<Suppliers />, { user: adminUser })

    await user.click(
      await screen.findByRole('button', { name: 'Add supplier' }),
    )
    const dialog = await screen.findByRole('dialog', { name: 'Create supplier' })
    await user.type(within(dialog).getByLabelText('Supplier name'), 'Acme Supply')
    await user.click(
      within(dialog).getByRole('button', { name: 'Create supplier' }),
    )

    expect(
      await within(dialog).findByText(
        /A supplier with this name already exists\. Choose a different name\./,
      ),
    ).toBeInTheDocument()
    expect(await screen.findByText('Supplier not created')).toBeInTheDocument()
  })

  it('shows an API error and reloads with Try again', async () => {
    const user = setupUser()
    mockFetch(suppliersHandler({ failFirst: true }))
    renderWithProviders(<Suppliers />, { user: staffUser })

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent(
      'The server could not complete the request. Try again.',
    )
    await user.click(within(alert).getByRole('button', { name: 'Try again' }))
    expect(await screen.findByText('Acme Supply')).toBeInTheDocument()
  })
})
