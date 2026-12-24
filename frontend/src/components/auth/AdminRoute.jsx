import { Navigate, Outlet } from 'react-router-dom'
import { useAuth } from '../../auth/useAuth.js'

// Client-side guard for admin-only pages. The backend still checks every
// request, so this only keeps STAFF users out of admin screens.
function AdminRoute() {
  const { isAdmin } = useAuth()

  if (!isAdmin) {
    return <Navigate to="/" replace />
  }

  return <Outlet />
}

export default AdminRoute
