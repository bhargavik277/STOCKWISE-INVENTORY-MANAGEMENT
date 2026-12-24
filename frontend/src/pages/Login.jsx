import { Boxes, CircleAlert, LockKeyhole, Mail } from 'lucide-react'
import { useState } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth/useAuth.js'
import { getApiErrorMessage } from '../lib/api.js'

function Login() {
  const { status, login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const from = location.state?.from?.pathname || '/'

  if (status === 'authenticated') {
    return <Navigate to={from} replace />
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    if (submitting) return
    setError('')
    setSubmitting(true)
    try {
      await login(email.trim(), password)
      navigate(from, { replace: true })
    } catch (requestError) {
      setError(
        getApiErrorMessage(requestError, 'Could not sign in. Try again.'),
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="grid min-h-screen bg-slate-100 lg:grid-cols-2">
      <div className="relative hidden flex-col justify-between overflow-hidden bg-navy-950 p-10 text-navy-100 lg:flex">
        <div className="flex items-center gap-3">
          <span className="grid size-10 place-items-center rounded-xl bg-indigo-500 text-white shadow-lg shadow-indigo-500/25">
            <Boxes className="size-5" />
          </span>
          <div>
            <p className="text-lg font-semibold tracking-tight text-white">
              Stockwise
            </p>
            <p className="text-[11px] font-medium uppercase tracking-widest text-navy-300">
              Inventory Management
            </p>
          </div>
        </div>

        <div className="max-w-md">
          <p className="text-xs font-semibold uppercase tracking-widest text-indigo-300">
            Inventory clarity
          </p>
          <h1 className="mt-3 text-3xl font-semibold tracking-tight text-white">
            Live stock, clear decisions.
          </h1>
          <p className="mt-4 text-sm leading-relaxed text-navy-200">
            Track products, stock movements and low-stock risk in one
            workspace. Every number comes from your live inventory database.
          </p>
        </div>

        <p className="text-xs text-navy-400">
          Stockwise <span className="text-navy-600">·</span> Inventory
          Management
        </p>
      </div>

      <div className="flex items-center justify-center px-4 py-10 sm:px-8">
        <div className="w-full max-w-md">
          <div className="mb-8 flex items-center gap-3 lg:hidden">
            <span className="grid size-10 place-items-center rounded-xl bg-indigo-500 text-white shadow-lg shadow-indigo-500/25">
              <Boxes className="size-5" />
            </span>
            <div>
              <p className="text-lg font-semibold tracking-tight text-navy-950">
                Stockwise
              </p>
              <p className="text-[11px] font-medium uppercase tracking-widest text-slate-500">
                Inventory Management
              </p>
            </div>
          </div>

          <div className="stagger-item rounded-2xl border border-slate-200/80 bg-white p-6 shadow-card sm:p-8">
            <h2 className="text-2xl font-semibold tracking-tight text-navy-950">
              Sign in
            </h2>
            <p className="mt-1.5 text-sm text-slate-500">
              Use your Stockwise account to open the dashboard.
            </p>

            {error && (
              <p
                role="alert"
                className="mt-5 flex items-start gap-2 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-700 ring-1 ring-inset ring-rose-200"
              >
                <CircleAlert className="mt-0.5 size-4 shrink-0" />
                <span>{error}</span>
              </p>
            )}

            <form onSubmit={handleSubmit} className="mt-6 space-y-4">
              <div>
                <label
                  htmlFor="login-email"
                  className="text-sm font-medium text-slate-700"
                >
                  Email address
                </label>
                <div className="relative mt-1.5">
                  <Mail
                    className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-400"
                    aria-hidden="true"
                  />
                  <input
                    id="login-email"
                    type="email"
                    autoComplete="email"
                    required
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                    className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-9 pr-3 text-sm text-navy-950 shadow-sm transition focus:border-indigo-400 focus:ring-2 focus:ring-indigo-500/20"
                    placeholder="you@company.com"
                  />
                </div>
              </div>

              <div>
                <label
                  htmlFor="login-password"
                  className="text-sm font-medium text-slate-700"
                >
                  Password
                </label>
                <div className="relative mt-1.5">
                  <LockKeyhole
                    className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-400"
                    aria-hidden="true"
                  />
                  <input
                    id="login-password"
                    type="password"
                    autoComplete="current-password"
                    required
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-9 pr-3 text-sm text-navy-950 shadow-sm transition focus:border-indigo-400 focus:ring-2 focus:ring-indigo-500/20"
                    placeholder="Enter your password"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="btn-motion inline-flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm shadow-indigo-600/20 hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {submitting ? 'Signing in…' : 'Sign in'}
              </button>
            </form>

            <p className="mt-5 text-xs leading-relaxed text-slate-500">
              New staff accounts are created by an administrator.
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}

export default Login
