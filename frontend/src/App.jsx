import { Navigate, Route, Routes } from 'react-router-dom'
import AdminRoute from './components/auth/AdminRoute.jsx'
import ProtectedRoute from './components/auth/ProtectedRoute.jsx'
import AppLayout from './components/layout/AppLayout.jsx'
import Analytics from './pages/Analytics.jsx'
import Categories from './pages/Categories.jsx'
import Dashboard from './pages/Dashboard.jsx'
import Login from './pages/Login.jsx'
import ProductDetail from './pages/ProductDetail.jsx'
import Products from './pages/Products.jsx'
import StockMovements from './pages/StockMovements.jsx'
import Suppliers from './pages/Suppliers.jsx'
import Users from './pages/Users.jsx'

function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<ProtectedRoute />}>
        <Route element={<AppLayout />}>
          <Route index element={<Dashboard />} />
          <Route path="analytics" element={<Analytics />} />
          <Route path="products" element={<Products />} />
          <Route path="products/:productId" element={<ProductDetail />} />
          <Route path="categories" element={<Categories />} />
          <Route path="suppliers" element={<Suppliers />} />
          <Route path="stock-movements" element={<StockMovements />} />
          <Route element={<AdminRoute />}>
            <Route path="users" element={<Users />} />
          </Route>
        </Route>
      </Route>
      {/* Unknown paths return to the dashboard until more pages exist. */}
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default App
