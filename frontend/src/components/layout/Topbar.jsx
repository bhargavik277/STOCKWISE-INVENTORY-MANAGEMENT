import {
  ChevronDown,
  ExternalLink,
  LogOut,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
} from 'lucide-react'
import { useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../../auth/useAuth.js'
import { API_DOCS_URL } from '../../lib/api.js'
import { getInitials } from '../../lib/format.js'
import { Dropdown, DropdownItem } from '../ui/Dropdown.jsx'

const pageMetadata = [
  { to: '/', section: 'Overview', title: 'Dashboard' },
  { to: '/analytics', section: 'Insights', title: 'Analytics' },
  { to: '/users', section: 'Administration', title: 'Users' },
  { to: '/products', section: 'Inventory', title: 'Products' },
  { to: '/categories', section: 'Inventory', title: 'Categories' },
  { to: '/stock-movements', section: 'Inventory', title: 'Stock operations' },
  { to: '/suppliers', section: 'Procurement', title: 'Suppliers' },
]

function getPageMetadata(pathname) {
  const exact = pageMetadata.find((entry) => entry.to === pathname)
  if (exact) return exact

  if (/^\/products\/[^/]+$/.test(pathname)) {
    return { section: 'Inventory', title: 'Product details' }
  }

  const nested = pageMetadata
    .filter((entry) => entry.to !== '/')
    .sort((a, b) => b.to.length - a.to.length)
    .find((entry) => pathname.startsWith(`${entry.to}/`))

  return nested || { section: 'Workspace', title: 'Stockwise' }
}

function Topbar({ onOpenSidebar, onToggleSidebar, sidebarCollapsed }) {
  const location = useLocation()
  const navigate = useNavigate()
  const { user, logout } = useAuth()
  const [menuOpen, setMenuOpen] = useState(false)
  const page = getPageMetadata(location.pathname)

  const fullName = user?.full_name || user?.email || 'Account'
  const role = user?.role || ''
  const initials = getInitials(user?.full_name, user?.email)

  const menuTriggerRef = useRef(null)
  const handleLogout = () => {
    setMenuOpen(false)
    logout()
    navigate('/login', { replace: true })
  }

  return (
    <header
      className="sticky top-0 z-20 flex h-16 items-center justify-between gap-3 border-b border-slate-200/70 bg-white/90 px-4 backdrop-blur-md sm:px-6 lg:px-10"
    >
      <div className="flex min-w-0 items-center gap-2 sm:gap-3">
        <button
          type="button"
          ref={menuTriggerRef}
          onClick={() => onOpenSidebar(menuTriggerRef.current)}
          className="btn-motion grid size-9 shrink-0 place-items-center rounded-lg text-slate-600 hover:bg-slate-100 hover:text-navy-950 lg:hidden"
          aria-label="Open navigation"
        >
          <Menu className="size-5" />
        </button>
        <button
          type="button"
          onClick={onToggleSidebar}
          className="btn-motion hidden size-9 shrink-0 place-items-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-navy-950 lg:grid"
          aria-label={
            sidebarCollapsed ? 'Expand navigation' : 'Collapse navigation'
          }
          title={
            sidebarCollapsed ? 'Expand navigation' : 'Collapse navigation'
          }
        >
          {sidebarCollapsed ? (
            <PanelLeftOpen className="size-5" />
          ) : (
            <PanelLeftClose className="size-5" />
          )}
        </button>

        <div
          className="hidden h-5 w-px bg-slate-200 sm:block"
          aria-hidden="true"
        />

        <nav aria-label="Breadcrumb" className="min-w-0">
          <ol className="flex min-w-0 items-center gap-2 text-sm">
            <li className="hidden sm:block">
              <span className="text-slate-400">{page.section}</span>
            </li>
            <li className="hidden text-slate-300 sm:block" aria-hidden="true">
              /
            </li>
            <li className="min-w-0">
              <span
                aria-current="page"
                className="block truncate font-semibold tracking-tight text-navy-950"
              >
                {page.title}
              </span>
            </li>
          </ol>
        </nav>
      </div>

      <div className="flex shrink-0 items-center gap-2 sm:gap-3">
        {API_DOCS_URL && (
          <>
            <a
              href={API_DOCS_URL}
              target="_blank"
              rel="noreferrer"
              aria-label="API docs"
              className="btn-motion inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-sm font-medium text-slate-500 hover:bg-slate-100 hover:text-indigo-600"
            >
              <span className="hidden sm:inline">API docs</span>
              <ExternalLink className="size-3.5" />
            </a>

            <div
              className="hidden h-5 w-px bg-slate-200 sm:block"
              aria-hidden="true"
            />
          </>
        )}

        <Dropdown
          open={menuOpen}
          onClose={() => setMenuOpen(false)}
          trigger={
            <button
              type="button"
              onClick={() => setMenuOpen((current) => !current)}
              aria-haspopup="menu"
              aria-expanded={menuOpen}
              aria-label={`Account menu for ${fullName}`}
              className="btn-motion flex items-center gap-2.5 rounded-full py-1 pl-1 pr-1.5 text-left hover:bg-slate-100 sm:rounded-lg sm:pr-2.5"
            >
              <span
                aria-hidden="true"
                className="grid size-8 shrink-0 place-items-center rounded-full bg-indigo-600 text-[11px] font-semibold tracking-wide text-white ring-2 ring-indigo-100"
              >
                {initials}
              </span>
              <span className="hidden min-w-0 flex-col leading-tight md:flex">
                <span className="max-w-40 truncate text-sm font-semibold tracking-tight text-navy-950">
                  {fullName}
                </span>
                {role && (
                  <span className="text-[10px] font-semibold uppercase tracking-widest text-slate-500">
                    {role}
                  </span>
                )}
              </span>
              <ChevronDown
                aria-hidden="true"
                className={`hidden size-4 shrink-0 text-slate-400 transition-transform duration-200 md:block ${
                  menuOpen ? 'rotate-180' : ''
                }`}
              />
            </button>
          }
        >
          <div className="min-w-52 px-3 pb-2 pt-1.5 md:hidden">
            <p className="truncate text-sm font-semibold tracking-tight text-navy-950">
              {fullName}
            </p>
            {role && (
              <p className="mt-0.5 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
                {role}
              </p>
            )}
          </div>
          {role && (
            <div
              className="mx-1 mb-1 hidden h-px bg-slate-100 md:block"
              aria-hidden="true"
            />
          )}
          <DropdownItem icon={LogOut} tone="danger" onClick={handleLogout}>
            Log out
          </DropdownItem>
        </Dropdown>
      </div>
    </header>
  )
}

export default Topbar
