import {
  ArrowLeftRight,
  Boxes,
  ChartColumn,
  LayoutDashboard,
  Package,
  Tags,
  Truck,
  UserCog,
  X,
} from 'lucide-react'
import { forwardRef } from 'react'
import { NavLink } from 'react-router-dom'
import { useAuth } from '../../auth/useAuth.js'

// Navigation groups. STAFF users see read-only groups; ADMIN users also see
// the Administration group. Suppliers stay visible to both roles because
// supplier reads are open to every signed-in user.
const navigation = [
  {
    label: 'Overview',
    items: [{ name: 'Dashboard', to: '/', icon: LayoutDashboard }],
  },
  {
    label: 'Inventory',
    items: [
      { name: 'Products', to: '/products', icon: Package },
      { name: 'Categories', to: '/categories', icon: Tags },
      { name: 'Stock Movements', to: '/stock-movements', icon: ArrowLeftRight },
    ],
  },
  {
    label: 'Analytics',
    items: [{ name: 'Analytics', to: '/analytics', icon: ChartColumn }],
  },
  {
    label: 'Procurement',
    items: [{ name: 'Suppliers', to: '/suppliers', icon: Truck }],
  },
  {
    label: 'Administration',
    adminOnly: true,
    items: [{ name: 'Users', to: '/users', icon: UserCog }],
  },
]

function labelMotion(collapsed) {
  return `overflow-hidden whitespace-nowrap transition-[max-width,opacity] duration-300 ease-out ${
    collapsed ? 'lg:max-w-0 lg:opacity-0' : 'lg:max-w-40 lg:opacity-100'
  }`
}

const Sidebar = forwardRef(function Sidebar({ open, collapsed, onClose }, ref) {
  const { isAdmin } = useAuth()

  // ADMIN sees every group. STAFF does not see admin-only groups.
  const navItems = navigation.filter((group) => isAdmin || !group.adminOnly)

  return (
    <aside
      ref={ref}
      className={`sidebar-shell fixed inset-y-0 left-0 z-40 flex w-72 flex-col overflow-x-hidden bg-navy-950 text-navy-100 lg:translate-x-0 ${
        open ? 'translate-x-0' : '-translate-x-full'
      } ${collapsed ? 'lg:w-20' : 'lg:w-72'}`}
      role={open ? 'dialog' : undefined}
      aria-modal={open ? true : undefined}
      aria-label={open ? 'Navigation menu' : undefined}
    >
      {/* Brand */}
      <div className="flex h-16 items-center justify-between border-b border-white/[0.08] px-5">
        <div className="flex min-w-0 items-center gap-3">
          <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-indigo-500 text-white shadow-lg shadow-indigo-950/30">
            <Boxes className="size-5" strokeWidth={2} />
          </span>
          <div className={labelMotion(collapsed)}>
            <p className="text-[15px] font-semibold tracking-tight text-white">
              Stockwise
            </p>
            <p className="mt-0.5 text-[10px] font-medium uppercase tracking-[0.18em] text-navy-400">
              Inventory
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="btn-motion grid size-8 shrink-0 place-items-center rounded-lg text-navy-300 hover:bg-white/10 hover:text-white lg:hidden"
          aria-label="Close navigation"
        >
          <X className="size-5" />
        </button>
      </div>

      {/* Navigation */}
      <nav className="flex-1 space-y-7 overflow-y-auto overflow-x-hidden px-3 py-7">
        {navItems.map((group) => (
          <div key={group.label} className="space-y-2">
            <p
              className={`overflow-hidden whitespace-nowrap px-3 text-[10px] font-semibold uppercase tracking-[0.18em] text-navy-400 transition-all duration-200 ${
                collapsed
                  ? 'lg:max-h-0 lg:pb-0 lg:opacity-0'
                  : 'lg:max-h-6 lg:pb-1 lg:opacity-100'
              } pb-1`}
            >
              {group.label}
            </p>
            <ul className="space-y-0.5">
              {group.items.map((item) => {
                const Icon = item.icon
                return (
                  <li key={item.name}>
                    <NavLink
                      to={item.to}
                      end
                      onClick={onClose}
                      title={collapsed ? item.name : undefined}
                      aria-label={collapsed ? item.name : undefined}
                      className={({ isActive }) =>
                        `group relative flex items-center gap-3 rounded-lg px-3 py-2.5 text-[13.5px] font-medium transition-colors duration-200 ${
                          collapsed ? 'lg:justify-center lg:px-0' : ''
                        } ${
                          isActive
                            ? 'bg-white/[0.07] text-white'
                            : 'text-navy-300 hover:bg-white/[0.04] hover:text-white'
                        }`
                      }
                    >
                      {({ isActive }) => (
                        <>
                          {isActive && (
                            <span
                              className="nav-indicator absolute inset-y-2 left-0 w-[2px] rounded-full bg-indigo-400"
                              aria-hidden="true"
                            />
                          )}
                          <Icon
                            className={`size-[18px] shrink-0 transition-colors duration-200 ${
                              isActive
                                ? 'text-indigo-300'
                                : 'text-navy-400 group-hover:text-navy-200'
                            }`}
                          />
                          <span className={labelMotion(collapsed)}>
                            {item.name}
                          </span>
                        </>
                      )}
                    </NavLink>
                  </li>
                )
              })}
            </ul>
          </div>
        ))}
      </nav>

      {/* Version note */}
      <div className="border-t border-white/[0.08] px-5 py-4">
        <p
          className={`overflow-hidden whitespace-nowrap text-[11px] tracking-wide text-navy-400 transition-all duration-300 ${
            collapsed ? 'lg:max-w-0 lg:opacity-0' : 'lg:max-w-full lg:opacity-100'
          }`}
        >
          Inventory workspace <span className="text-navy-600">·</span> v0.1.0
        </p>
      </div>
    </aside>
  )
})

export default Sidebar