import { useEffect, useRef, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import Sidebar from './Sidebar.jsx'
import Topbar from './Topbar.jsx'

function AppLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const location = useLocation()
  const triggerRef = useRef(null)
  const sidebarRef = useRef(null)

  // Close the mobile navigation drawer with Escape.
  useEffect(() => {
    if (!sidebarOpen) return undefined
    const handleKeyDown = (event) => {
      if (event.key === 'Escape') {
        setSidebarOpen(false)
        return
      }
      if (event.key !== 'Tab') return
      // Keep keyboard focus inside the drawer while it is open.
      const sidebar = sidebarRef.current
      if (!sidebar) return
      const focusable = Array.from(
        sidebar.querySelectorAll(
          'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
        ),
      ).filter((element) => element.getClientRects().length > 0)
      if (focusable.length === 0) {
        event.preventDefault()
        return
      }
      const first = focusable[0]
      const last = focusable[focusable.length - 1]
      const active = document.activeElement
      if (!sidebar.contains(active)) {
        event.preventDefault()
        first.focus()
      } else if (event.shiftKey && active === first) {
        event.preventDefault()
        last.focus()
      } else if (!event.shiftKey && active === last) {
        event.preventDefault()
        first.focus()
      }
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [sidebarOpen])

  // Move focus into the drawer when opened and restore when closed.
  useEffect(() => {
    if (sidebarOpen) {
      const sidebar = sidebarRef.current
      const firstFocusable = sidebar?.querySelector(
        'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
      )
      if (firstFocusable) {
        window.setTimeout(() => firstFocusable.focus(), 0)
      }
    } else {
      const trigger = triggerRef.current
      if (trigger && trigger.isConnected) {
        window.setTimeout(() => trigger.focus(), 0)
      }
    }
  }, [sidebarOpen])

  return (
    <div className="min-h-screen bg-slate-50">
      <Sidebar
        ref={sidebarRef}
        open={sidebarOpen}
        collapsed={sidebarCollapsed}
        onClose={() => setSidebarOpen(false)}
      />

      {/* Mobile overlay behind the open sidebar */}
      <div
        className={`fixed inset-0 z-30 bg-navy-950/60 backdrop-blur-sm transition-opacity duration-300 lg:hidden ${
          sidebarOpen ? 'opacity-100' : 'pointer-events-none opacity-0'
        }`}
        onClick={() => setSidebarOpen(false)}
        aria-hidden="true"
      />

      <div
        className={`content-shift ${
          sidebarCollapsed ? 'lg:pl-20' : 'lg:pl-72'
        }`}
      >
        <Topbar
          onOpenSidebar={(trigger) => {
            triggerRef.current = trigger
            setSidebarOpen(true)
          }}
          onToggleSidebar={() => setSidebarCollapsed((current) => !current)}
          sidebarCollapsed={sidebarCollapsed}
        />
        <main
          className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-10 lg:py-10"
          inert={sidebarOpen}
        >
          <div key={location.pathname} className="page-enter">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  )
}

export default AppLayout