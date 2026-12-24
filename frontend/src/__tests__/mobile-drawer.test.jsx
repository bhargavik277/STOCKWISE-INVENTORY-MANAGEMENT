import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { AuthContext } from '../auth/authContext.js'
import { makeAuth, staffUser } from '../test/utils.jsx'
import Sidebar from '../components/layout/Sidebar.jsx'

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('Mobile navigation drawer accessibility', () => {
  it('renders sidebar with dialog attributes when open', () => {
    const auth = makeAuth(staffUser)
    render(
      <MemoryRouter initialEntries={['/']}>
        <AuthContext.Provider value={auth}>
          <Sidebar open collapsed={false} onClose={() => {}} />
        </AuthContext.Provider>
      </MemoryRouter>,
    )

    const sidebar = screen.getByRole('dialog', { name: /navigation menu/i })
    expect(sidebar).toBeInTheDocument()
    expect(sidebar).toHaveAttribute('aria-modal', 'true')
  })

  it('renders sidebar close button with accessible label', () => {
    const auth = makeAuth(staffUser)
    render(
      <MemoryRouter initialEntries={['/']}>
        <AuthContext.Provider value={auth}>
          <Sidebar open collapsed={false} onClose={() => {}} />
        </AuthContext.Provider>
      </MemoryRouter>,
    )

    const closeButton = screen.getByRole('button', {
      name: /close navigation/i,
    })
    expect(closeButton).toBeInTheDocument()
  })

  it('does not have dialog attributes when closed', () => {
    const auth = makeAuth(staffUser)
    render(
      <MemoryRouter initialEntries={['/']}>
        <AuthContext.Provider value={auth}>
          <Sidebar open={false} collapsed={false} onClose={() => {}} />
        </AuthContext.Provider>
      </MemoryRouter>,
    )

    expect(
      screen.queryByRole('dialog', { name: /navigation menu/i }),
    ).not.toBeInTheDocument()
  })
})
