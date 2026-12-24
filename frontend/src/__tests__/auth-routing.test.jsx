import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from '../App.jsx'
import AuthProvider from '../auth/AuthProvider.jsx'
import AdminRoute from '../components/auth/AdminRoute.jsx'
import ProtectedRoute from '../components/auth/ProtectedRoute.jsx'
import Sidebar from '../components/layout/Sidebar.jsx'
import Topbar from '../components/layout/Topbar.jsx'
import Login from '../pages/Login.jsx'
import ToastProvider from '../components/ui/ToastProvider.jsx'
import { AuthContext } from '../auth/authContext.js'
import {
  adminUser,
  apiError,
  jsonResponse,
  makeAuth,
  mockFetch,
  staffUser,
} from '../test/utils.jsx'

const TOKEN_KEY = 'stockwise.access_token'

afterEach(() => {
  vi.unstubAllGlobals()
})

function renderRouter(initialPath, routes, auth) {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <AuthContext.Provider value={auth}>
        <Routes>{routes}</Routes>
      </AuthContext.Provider>
    </MemoryRouter>,
  )
}

describe('ProtectedRoute', () => {
  it('sends unauthenticated visitors from a protected route to the login page', async () => {
    mockFetch(() => jsonResponse({ detail: 'not found' }, 404))
    render(
      <MemoryRouter initialEntries={['/products']}>
        <ToastProvider>
          <AuthProvider>
            <App />
          </AuthProvider>
        </ToastProvider>
      </MemoryRouter>,
    )

    expect(
      await screen.findByRole('heading', { name: 'Sign in' }),
    ).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Products' })).not.toBeInTheDocument()
  })

  it('shows a session-check message while a stored token is verified', () => {
    const auth = makeAuth(null, { status: 'loading' })
    renderRouter(
      '/products',
      <>
        <Route element={<ProtectedRoute />}>
          <Route path="/products" element={<div>Products page</div>} />
        </Route>
        <Route path="/login" element={<div>Login page</div>} />
      </>,
      auth,
    )

    expect(screen.getByText('Checking your session…')).toBeInTheDocument()
    expect(screen.queryByText('Products page')).not.toBeInTheDocument()
  })

  it('shows the protected content for an authenticated user', () => {
    renderRouter(
      '/products',
      <>
        <Route element={<ProtectedRoute />}>
          <Route path="/products" element={<div>Products page</div>} />
        </Route>
        <Route path="/login" element={<div>Login page</div>} />
      </>,
      makeAuth(staffUser),
    )

    expect(screen.getByText('Products page')).toBeInTheDocument()
  })
})

describe('AdminRoute and role visibility', () => {
  const adminRoutes = (
    <>
      <Route path="/" element={<div>Dashboard home</div>} />
      <Route element={<AdminRoute />}>
        <Route path="/users" element={<div>User management</div>} />
      </Route>
    </>
  )

  it('allows an ADMIN user to open the admin route', () => {
    renderRouter('/users', adminRoutes, makeAuth(adminUser))
    expect(screen.getByText('User management')).toBeInTheDocument()
  })

  it('redirects a STAFF user from the admin route to the dashboard', () => {
    renderRouter('/users', adminRoutes, makeAuth(staffUser))
    expect(screen.getByText('Dashboard home')).toBeInTheDocument()
    expect(screen.queryByText('User management')).not.toBeInTheDocument()
  })

  it('shows the Users link to ADMIN users only', () => {
    const { unmount } = render(
      <MemoryRouter>
        <AuthContext.Provider value={makeAuth(adminUser)}>
          <Sidebar open collapsed={false} onClose={() => {}} />
        </AuthContext.Provider>
      </MemoryRouter>,
    )
    expect(screen.getByRole('link', { name: 'Users' })).toBeInTheDocument()
    unmount()

    render(
      <MemoryRouter>
        <AuthContext.Provider value={makeAuth(staffUser)}>
          <Sidebar open collapsed={false} onClose={() => {}} />
        </AuthContext.Provider>
      </MemoryRouter>,
    )
    expect(screen.queryByRole('link', { name: 'Users' })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Suppliers' })).toBeInTheDocument()
  })
})

describe('AuthProvider, login and logout', () => {
  it('signs in, stores the token and opens the protected page', async () => {
    const user = userEvent.setup()
    const fetchMock = mockFetch((url, options) => {
      if (url.endsWith('/auth/login') && options.method === 'POST') {
        return jsonResponse({
          access_token: 'login-token',
          token_type: 'bearer',
          expires_in: 1800,
        })
      }
      if (url.endsWith('/auth/me')) {
        return jsonResponse(staffUser)
      }
      return apiError(404, 'Not found')
    })

    render(
      <MemoryRouter initialEntries={['/login']}>
        <ToastProvider>
          <AuthProvider>
            <Routes>
              <Route path="/login" element={<Login />} />
              <Route path="/" element={<div>Dashboard home</div>} />
            </Routes>
          </AuthProvider>
        </ToastProvider>
      </MemoryRouter>,
    )

    await user.type(screen.getByLabelText('Email address'), ' staff@example.com ')
    await user.type(screen.getByLabelText('Password'), 'Stockwise123')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(await screen.findByText('Dashboard home')).toBeInTheDocument()
    expect(window.localStorage.getItem(TOKEN_KEY)).toBe('login-token')

    const loginCall = fetchMock.mock.calls.find(([url]) =>
      String(url).endsWith('/auth/login'),
    )
    expect(JSON.parse(loginCall[1].body)).toEqual({
      email: 'staff@example.com',
      password: 'Stockwise123',
    })
    const meCall = fetchMock.mock.calls.find(([url]) =>
      String(url).endsWith('/auth/me'),
    )
    expect(meCall[1].headers.Authorization).toBe('Bearer login-token')
  })

  it('shows the API error when login fails', async () => {
    const user = userEvent.setup()
    mockFetch(() => apiError(401, 'Incorrect email or password.'))

    render(
      <MemoryRouter initialEntries={['/login']}>
        <ToastProvider>
          <AuthProvider>
            <Routes>
              <Route path="/login" element={<Login />} />
            </Routes>
          </AuthProvider>
        </ToastProvider>
      </MemoryRouter>,
    )

    await user.type(screen.getByLabelText('Email address'), 'bad@example.com')
    await user.type(screen.getByLabelText('Password'), 'WrongPass1')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(
      await screen.findByText('Your session has ended. Sign in again.'),
    ).toBeInTheDocument()
    expect(window.localStorage.getItem(TOKEN_KEY)).toBeNull()
  })

  it('shows a friendly message when login is rate limited', async () => {
    const user = userEvent.setup()
    mockFetch(() =>
      jsonResponse(
        { detail: 'Too many attempts. Please wait and try again.' },
        429,
        { 'Retry-After': '120' },
      ),
    )

    render(
      <MemoryRouter initialEntries={['/login']}>
        <ToastProvider>
          <AuthProvider>
            <Routes>
              <Route path="/login" element={<Login />} />
            </Routes>
          </AuthProvider>
        </ToastProvider>
      </MemoryRouter>,
    )

    expect(
      screen.queryByText(/public staff registration endpoint/i),
    ).not.toBeInTheDocument()

    await user.type(screen.getByLabelText('Email address'), 'staff@example.com')
    await user.type(screen.getByLabelText('Password'), 'Stockwise123')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(
      await screen.findByText(
        'Too many attempts. Try again in 120 seconds.',
        {},
        { timeout: 3000 },
      ),
    ).toBeInTheDocument()
    expect(window.localStorage.getItem(TOKEN_KEY)).toBeNull()
  })

  it('removes the stored token and returns to login on logout', async () => {
    const user = userEvent.setup()
    window.localStorage.setItem(TOKEN_KEY, 'persisted-token')
    mockFetch((url) => {
      if (url.endsWith('/auth/me')) return jsonResponse(adminUser)
      return apiError(404, 'Not found')
    })

    render(
      <MemoryRouter initialEntries={['/']}>
        <ToastProvider>
          <AuthProvider>
            <Routes>
              <Route
                path="/"
                element={
                  <Topbar
                    onOpenSidebar={() => {}}
                    onToggleSidebar={() => {}}
                    sidebarCollapsed={false}
                  />
                }
              />
              <Route path="/login" element={<div>Login screen</div>} />
            </Routes>
          </AuthProvider>
        </ToastProvider>
      </MemoryRouter>,
    )

    const menuButton = await screen.findByRole('button', {
      name: 'Account menu for Asha Admin',
    })
    await user.click(menuButton)
    await user.click(screen.getByRole('menuitem', { name: 'Log out' }))

    expect(await screen.findByText('Login screen')).toBeInTheDocument()
    await waitFor(() =>
      expect(window.localStorage.getItem(TOKEN_KEY)).toBeNull(),
    )
  })
})
