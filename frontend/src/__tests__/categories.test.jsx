import { screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import Categories from '../pages/Categories.jsx'
import {
  adminUser,
  apiError,
  category,
  jsonResponse,
  mockFetch,
  parseCall,
  renderWithProviders,
  setupUser,
  staffUser,
} from '../test/utils.jsx'

afterEach(() => {
  vi.unstubAllGlobals()
})

const categories = [
  category(),
  category({
    id: 2,
    name: 'Office Tools',
    description: 'Pens and paper',
    created_at: '2026-02-02T10:00:00Z',
  }),
]

function categoriesHandler({ failFirst = false } = {}) {
  let listCalls = 0
  return (url, options = {}) => {
    const { pathname } = parseCall(url)
    const method = options.method || 'GET'
    if (method === 'GET' && pathname === '/api/v1/categories') {
      listCalls += 1
      if (failFirst && listCalls === 1) return apiError(500, 'Server error')
      return jsonResponse(categories)
    }
    if (method === 'POST' && pathname === '/api/v1/categories') {
      return jsonResponse(category({ id: 3, name: 'Gadgets' }), 201)
    }
    if (method === 'PUT' && pathname === '/api/v1/categories/1') {
      return jsonResponse(category({ name: 'Gadgets' }))
    }
    if (method === 'DELETE' && pathname === '/api/v1/categories/1') {
      return jsonResponse(null, 204)
    }
    return apiError(404, 'Not found')
  }
}

describe('Categories page', () => {
  it('renders categories for STAFF users without admin controls', async () => {
    mockFetch(categoriesHandler())
    renderWithProviders(<Categories />, { user: staffUser })

    expect(await screen.findByText('Electronics')).toBeInTheDocument()
    expect(screen.getAllByText('Office Tools').length).toBeGreaterThan(0)
    expect(
      screen.queryByRole('button', { name: 'Add category' }),
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole('button', { name: 'Actions for Electronics' }),
    ).not.toBeInTheDocument()
  })

  it('filters categories by name or description as the user types', async () => {
    const user = setupUser()
    mockFetch(categoriesHandler())
    renderWithProviders(<Categories />, { user: staffUser })

    await screen.findByText('Electronics')
    await user.type(
      screen.getByLabelText('Search categories by name or description'),
      'paper',
    )

    expect(
      screen.getByText(
        (_, element) =>
          element?.tagName === 'P' &&
          element.textContent.replace(/\s+/g, ' ').trim() ===
            '1 of 2 categories match',
      ),
    ).toBeInTheDocument()
    expect(screen.queryByText('Electronics')).not.toBeInTheDocument()
    expect(screen.getAllByText('Office Tools').length).toBeGreaterThan(0)

    await user.click(screen.getByRole('button', { name: 'Clear search' }))
    expect(screen.getAllByText('Electronics').length).toBeGreaterThan(0)
  })

  it('lets an ADMIN edit a category and shows the updated toast', async () => {
    const user = setupUser()
    const fetchMock = mockFetch(categoriesHandler())
    renderWithProviders(<Categories />, { user: adminUser })

    expect(
      await screen.findByRole('button', { name: 'Add category' }),
    ).toBeInTheDocument()
    await user.click(
      screen.getByRole('button', { name: 'Actions for Electronics' }),
    )
    await user.click(screen.getByRole('menuitem', { name: 'Edit category' }))

    const dialog = await screen.findByRole('dialog', { name: 'Edit category' })
    const nameInput = within(dialog).getByLabelText('Category name')
    expect(nameInput).toHaveValue('Electronics')
    await user.clear(nameInput)
    await user.type(nameInput, 'Gadgets')
    await user.click(within(dialog).getByRole('button', { name: 'Save changes' }))

    const putCall = fetchMock.mock.calls.find(
      ([url, options]) =>
        String(url).endsWith('/api/v1/categories/1') &&
        options?.method === 'PUT',
    )
    expect(JSON.parse(putCall[1].body)).toEqual({
      name: 'Gadgets',
      description: 'Devices and parts',
    })
    expect(await screen.findByText('Category updated')).toBeInTheDocument()
  })

  it('lets an ADMIN delete a category after confirmation', async () => {
    const user = setupUser()
    const fetchMock = mockFetch(categoriesHandler())
    renderWithProviders(<Categories />, { user: adminUser })

    await user.click(
      await screen.findByRole('button', { name: 'Actions for Electronics' }),
    )
    await user.click(screen.getByRole('menuitem', { name: 'Delete category' }))

    const dialog = await screen.findByRole('dialog', { name: 'Delete category' })
    expect(
      within(dialog).getByText(/does not delete its products/),
    ).toBeInTheDocument()
    await user.click(
      within(dialog).getByRole('button', { name: 'Delete category' }),
    )

    expect(
      fetchMock.mock.calls.some(
        ([url, options]) =>
          String(url).endsWith('/api/v1/categories/1') &&
          options?.method === 'DELETE',
      ),
    ).toBe(true)
    expect(await screen.findByText('Category deleted')).toBeInTheDocument()
  })

  it('validates the create form and reports a duplicate name from the API', async () => {
    const user = setupUser()
    const fetchMock = mockFetch((url, options = {}) => {
      const { pathname } = parseCall(url)
      if (pathname === '/api/v1/categories' && options.method === 'POST') {
        return apiError(409, 'A category with this name already exists.')
      }
      return categoriesHandler()(url, options)
    })
    renderWithProviders(<Categories />, { user: adminUser })

    await user.click(
      await screen.findByRole('button', { name: 'Add category' }),
    )
    const dialog = await screen.findByRole('dialog', { name: 'Create category' })
    await user.click(
      within(dialog).getByRole('button', { name: 'Create category' }),
    )
    expect(
      within(dialog).getByText('Category name is required.'),
    ).toBeInTheDocument()
    expect(
      fetchMock.mock.calls.some(([, options]) => options?.method === 'POST'),
    ).toBe(false)

    await user.type(within(dialog).getByLabelText('Category name'), 'Electronics')
    await user.click(
      within(dialog).getByRole('button', { name: 'Create category' }),
    )
    expect(
      await within(dialog).findByText(
        /A category with this name already exists\. Choose a different name\./,
      ),
    ).toBeInTheDocument()
    expect(await screen.findByText('Category not created')).toBeInTheDocument()
  })

  it('creates a category and reloads the list', async () => {
    const user = setupUser()
    const fetchMock = mockFetch(categoriesHandler())
    renderWithProviders(<Categories />, { user: adminUser })

    await user.click(
      await screen.findByRole('button', { name: 'Add category' }),
    )
    const dialog = await screen.findByRole('dialog', { name: 'Create category' })
    await user.type(within(dialog).getByLabelText('Category name'), '  Gadgets  ')
    await user.click(
      within(dialog).getByRole('button', { name: 'Create category' }),
    )

    const postCall = fetchMock.mock.calls.find(
      ([url, options]) =>
        String(url).endsWith('/api/v1/categories') &&
        options?.method === 'POST',
    )
    expect(JSON.parse(postCall[1].body)).toEqual({
      name: 'Gadgets',
      description: null,
    })
    expect(await screen.findByText('Category created')).toBeInTheDocument()
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.filter(
          ([url, options]) =>
            String(url).endsWith('/api/v1/categories') &&
            (!options?.method || options.method === 'GET'),
        ).length,
      ).toBeGreaterThanOrEqual(2),
    )
  })

  it('shows a load error and reloads with Try again', async () => {
    const user = setupUser()
    mockFetch(categoriesHandler({ failFirst: true }))
    renderWithProviders(<Categories />, { user: staffUser })

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent(
      'The server could not complete the request. Try again.',
    )
    await user.click(within(alert).getByRole('button', { name: 'Try again' }))
    expect(await screen.findByText('Electronics')).toBeInTheDocument()
  })
})
