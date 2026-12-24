import { AlertTriangle, RefreshCw } from 'lucide-react'
import { Component } from 'react'

// Catches unexpected render errors and shows a recovery screen instead of a
// blank page. Stack traces are never shown to the user.
export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { hasError: false }
  }

  static getDerivedStateFromError() {
    return { hasError: true }
  }

  componentDidCatch(error, info) {
    // Keep the error for diagnostics in development only. The UI never shows it.
    if (import.meta.env.DEV) {
      // eslint-disable-next-line no-console
      console.error('ErrorBoundary caught an error:', error, info)
    }
  }

  handleRetry = () => {
    this.setState({ hasError: false })
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="grid min-h-screen place-items-center bg-slate-50 px-4">
          <div
            className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 text-center shadow-card"
            role="alert"
          >
            <span className="mx-auto grid size-12 place-items-center rounded-2xl bg-rose-50 text-rose-600">
              <AlertTriangle className="size-6" />
            </span>
            <h1 className="mt-5 text-xl font-semibold tracking-tight text-navy-950">
              Something went wrong
            </h1>
            <p className="mt-2 text-sm leading-relaxed text-slate-500">
              An unexpected error occurred while rendering this page. You can
              try again or reload the application.
            </p>
            <div className="mt-6 flex flex-wrap justify-center gap-3">
              <button
                type="button"
                onClick={this.handleRetry}
                className="btn-motion inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm shadow-indigo-600/20 hover:bg-indigo-500"
              >
                <RefreshCw className="size-4" aria-hidden="true" />
                Try again
              </button>
              <button
                type="button"
                onClick={() => window.location.reload()}
                className="btn-motion inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 hover:border-slate-300 hover:bg-slate-50"
              >
                Reload page
              </button>
            </div>
          </div>
        </div>
      )
    }

    return this.props.children
  }
}