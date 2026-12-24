import { screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import Users from '../pages/Users.jsx'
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
} from '../test/utils.jsx'

afterEach(() => {
  vi.unstubAllGlobals()
})

function usersHandler({ failFirst = false, roleConflict = false } = {}) {
  let listCalls = 0
  return (url, options = {}) => {
    const { pathname } = parseCall(url)
    const method = options.method || 'GET'
    if (method === 'GET' && pathname === '/api/v1/users') {
      listCalls += 1
      if (failFirst && listCalls === 1) return apiError(500, 'Server error')
      return jsonResponse(paged([adminUser, staffUser]))
    }
    if (method === 'POST' && pathname === '/api/v1/users') {
      return jsonResponse(
        {
          ...staffUser,
          id: 5,
          full_name: 'New Staff',
          email: 'new.staff@example.com',
        },
        201,
      )
    }
    if (method === 'PATCH' && pathname === '/api/v1/users/2/role') {
      if (roleConflict) {
        return apiError(409, 'At least one active administrator is required.')
      }
      return jsonResponse({ ...staffUser, role: 'ADMIN' })
    }
    if (method === 'PATCH' && pathname === '/api/v1/users/2/status') {
      return jsonResponse({ ...staffUser, is_active: false })
    }
    return apiError(404, 'Not found')
  }
}

describe('Users page', () => {
  it('renders users, highlights the signed-in admin and changes a role', async () => {
    const user = setupUser()
    const fetchMock = mockFetch(usersHandler())
    renderWithProviders(<Users />, { user: adminUser })

    expect(await screen.findByText('Asha Admin')).toBeInTheDocument()
    expect(screen.getByText('You')).toBeInTheDocument()
    expect(screen.getByText('Ravi Staff')).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: 'Create user' }),
    ).toBeInTheDocument()

    await user.click(
      screen.getByRole('button', { name: 'Actions for Ravi Staff' }),
    )
    expect(
      screen.getByRole('menuitem', { name: 'Edit details' }),
    ).toBeInTheDocument()
    await user.click(screen.getByRole('menuitem', { name: 'Change role' }))

    const dialog = await screen.findByRole('dialog', {
      name: 'Change user role',
    })
    await user.click(
      within(dialog).getByRole('button', { name: 'Change to ADMIN' }),
    )

    const patchCall = fetchMock.mock.calls.find(
      ([url, options]) =>
        String(url).endsWith('/api/v1/users/2/role') &&
        options?.method === 'PATCH',
    )
    expect(JSON.parse(patchCall[1].body)).toEqual({ role: 'ADMIN' })
    expect(await screen.findByText('Role updated')).toBeInTheDocument()
    expect(
      screen.getByText('Ravi Staff is now an administrator.'),
    ).toBeInTheDocument()
  })

  it('sends search, role and status filters to the API', async () => {
    const user = setupUser()
    const fetchMock = mockFetch(usersHandler())
    renderWithProviders(<Users />, { user: adminUser })

    await screen.findByText('Ravi Staff')
    await user.type(
      screen.getByLabelText('Search users by name or email'),
      'ravi',
    )
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([url]) =>
          String(url).includes('/api/v1/users?page=1&page_size=10&search=ravi'),
        ),
      ).toBe(true),
    )

    await user.selectOptions(screen.getByLabelText('Filter by role'), 'STAFF')
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([url]) => String(url).includes('role=STAFF')),
      ).toBe(true),
    )

    await user.selectOptions(
      screen.getByLabelText('Filter by account status'),
      'active',
    )
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([url]) => String(url).includes('is_active=true')),
      ).toBe(true),
    )
  })

  it('deactivates a user after confirmation', async () => {
    const user = setupUser()
    const fetchMock = mockFetch(usersHandler())
    renderWithProviders(<Users />, { user: adminUser })

    await user.click(
      await screen.findByRole('button', { name: 'Actions for Ravi Staff' }),
    )
    await user.click(
      screen.getByRole('menuitem', { name: 'Deactivate account' }),
    )
    const dialog = await screen.findByRole('dialog', {
      name: 'Deactivate account',
    })
    await user.click(
      within(dialog).getByRole('button', { name: 'Deactivate account' }),
    )

    const patchCall = fetchMock.mock.calls.find(
      ([url, options]) =>
        String(url).endsWith('/api/v1/users/2/status') &&
        options?.method === 'PATCH',
    )
    expect(JSON.parse(patchCall[1].body)).toEqual({ is_active: false })
    expect(await screen.findByText('Account deactivated')).toBeInTheDocument()
  })

  it('validates the create-user form and submits a new account', async () => {
    const user = setupUser()
    const fetchMock = mockFetch(usersHandler())
    renderWithProviders(<Users />, { user: adminUser })

    await user.click(await screen.findByRole('button', { name: 'Create user' }))
    const dialog = await screen.findByRole('dialog', {
      name: 'Create staff account',
    })
    await user.click(
      within(dialog).getByRole('button', { name: 'Create account' }),
    )
    expect(within(dialog).getByText('Full name is required.')).toBeInTheDocument()
    expect(within(dialog).getByText('Email is required.')).toBeInTheDocument()
    expect(within(dialog).getByText('Password is required.')).toBeInTheDocument()
    expect(
      fetchMock.mock.calls.some(([, options]) => options?.method === 'POST'),
    ).toBe(false)

    await user.type(within(dialog).getByLabelText('Full name'), 'New Staff')
    await user.type(
      within(dialog).getByLabelText('Email address'),
      'new.staff@example.com',
    )
    await user.type(
      within(dialog).getByLabelText(/^Password$/),
      'Secret123',
    )
    await user.type(within(dialog).getByLabelText('Confirm password'), 'Secret123')
    await user.click(
      within(dialog).getByRole('button', { name: 'Create account' }),
    )

    const postCall = fetchMock.mock.calls.find(
      ([url, options]) =>
        String(url).endsWith('/api/v1/users') && options?.method === 'POST',
    )
    expect(JSON.parse(postCall[1].body)).toEqual({
      full_name: 'New Staff',
      email: 'new.staff@example.com',
      password: 'Secret123',
    })
    expect(await screen.findByText('User created')).toBeInTheDocument()
  })

  it('shows the 409 role-change conflict message', async () => {
    const user = setupUser()
    mockFetch(usersHandler({ roleConflict: true }))
    renderWithProviders(<Users />, { user: adminUser })

    await user.click(
      await screen.findByRole('button', { name: 'Actions for Ravi Staff' }),
    )
    await user.click(screen.getByRole('menuitem', { name: 'Change role' }))
    const dialog = await screen.findByRole('dialog', {
      name: 'Change user role',
    })
    await user.click(
      within(dialog).getByRole('button', { name: 'Change to ADMIN' }),
    )

    expect(
      await within(dialog).findByText(
        /At least one active administrator is required\. Activate or promote another administrator first, then try again\./,
      ),
    ).toBeInTheDocument()
    expect(await screen.findByText('Role not changed')).toBeInTheDocument()
  })

  it('shows a load error and reloads with Try again', async () => {
    const user = setupUser()
    mockFetch(usersHandler({ failFirst: true }))
    renderWithProviders(<Users />, { user: adminUser })

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent(
      'The server could not complete the request. Try again.',
    )
    await user.click(within(alert).getByRole('button', { name: 'Try again' }))
    expect(await screen.findByText('Ravi Staff')).toBeInTheDocument()
  })
})
