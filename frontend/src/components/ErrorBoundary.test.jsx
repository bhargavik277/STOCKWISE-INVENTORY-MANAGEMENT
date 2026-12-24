import { render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import ErrorBoundary from './ErrorBoundary.jsx'

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('Error Boundary', () => {
  it('renders children normally when there is no error', () => {
    render(
      <ErrorBoundary>
        <h1 data-testid='error-content'>Hello World</h1>
      </ErrorBoundary>,
    )

    expect(screen.getByTestId('error-content')).toBeInTheDocument()
  })

  it('renders fallback UI when a descendant component throws during render', () => {
    const ThrowingComponent = () => {
      throw new Error('Render error')
    }

    render(
      <ErrorBoundary>
        <ThrowingComponent />
      </ErrorBoundary>,
    )

    const fallback = screen.getByRole('alert')
    expect(fallback).toBeInTheDocument()
    expect(fallback).toHaveTextContent('Something went wrong')
  })

  it('does not expose stack traces or sensitive details to the user', () => {
    const ThrowingComponent = () => {
      throw new Error('Secret info')
    }

    render(
      <ErrorBoundary>
        <ThrowingComponent />
      </ErrorBoundary>,
    )

    const fallback = screen.getByRole('alert')
    expect(fallback).toBeInTheDocument()
    expect(fallback).toHaveTextContent('Something went wrong')
    expect(fallback).not.toHaveTextContent('Secret info')
  })

  it('shows a Try again button in the fallback', () => {
    const ThrowingComponent = () => {
      throw new Error('Test error')
    }

    render(
      <ErrorBoundary>
        <ThrowingComponent />
      </ErrorBoundary>,
    )

    expect(screen.getByRole('button', { name: /try again/i })).toBeInTheDocument()
  })

  it('shows a reload page button in the fallback', () => {
    const ThrowingComponent = () => {
      throw new Error('Test error')
    }

    render(
      <ErrorBoundary>
        <ThrowingComponent />
      </ErrorBoundary>,
    )

    expect(screen.getByRole('button', { name: /reload page/i })).toBeInTheDocument()
  })
})
