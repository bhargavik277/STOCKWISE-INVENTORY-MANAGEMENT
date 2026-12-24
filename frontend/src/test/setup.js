import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

afterEach(() => {
  cleanup()
  window.localStorage.clear()
})

// jsdom does not implement matchMedia or ResizeObserver. Tests run with
// reduced motion on, so animated counters show their final value at once.
Object.defineProperty(window, 'matchMedia', {
  writable: true,
  value: vi.fn().mockImplementation((query) => ({
    matches: query === '(prefers-reduced-motion: reduce)',
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  })),
})

class ResizeObserverStub {
  observe() {}
  unobserve() {}
  disconnect() {}
}

globalThis.ResizeObserver = ResizeObserverStub

// jsdom has no layout, so getClientRects() is always empty. The Modal focus
// trap uses it to skip hidden elements; return one rect so focusable elements
// look visible in tests.
Element.prototype.getClientRects = function getClientRects() {
  return [
    { x: 0, y: 0, top: 0, left: 0, right: 1, bottom: 1, width: 1, height: 1 },
  ]
}
