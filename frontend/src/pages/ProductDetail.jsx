import {
  ArrowLeft,
  CircleAlert,
  Package,
  Pencil,
  Trash2,
} from 'lucide-react'
import { useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { useAuth } from '../auth/useAuth.js'
import DeleteProductModal from '../components/products/DeleteProductModal.jsx'
import ProductFormModal from '../components/products/ProductFormModal.jsx'
import ProductStatusBadge from '../components/products/ProductStatusBadge.jsx'
import { Skeleton } from '../components/ui/Skeleton.jsx'
import { useApiResource } from '../hooks/useApiResource.js'
import { useToast } from '../hooks/useToast.js'
import {
  getApiErrorMessage,
  getCategories,
  getCategory,
  getProduct,
  getSupplier,
  getSuppliers,
} from '../lib/api.js'
import {
  formatCurrencyINR,
  formatDateTime,
  formatNumber,
} from '../lib/format.js'

const primaryButton =
  'btn-motion inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm shadow-indigo-600/20 hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50'
const dangerOutlineButton =
  'btn-motion inline-flex items-center justify-center gap-2 rounded-lg border border-rose-200 bg-white px-4 py-2.5 text-sm font-medium text-rose-700 hover:border-rose-300 hover:bg-rose-50 disabled:cursor-not-allowed disabled:opacity-50'

function DetailItem({ label, children }) {
  return (
    <div className="border-t border-slate-200 py-5 sm:pr-6">
      <dt className="text-[11px] font-semibold uppercase tracking-[0.16em] text-slate-500">
        {label}
      </dt>
      <dd className="mt-2 text-lg font-semibold tracking-tight text-navy-950">
        {children}
      </dd>
    </div>
  )
}

function DetailSkeleton() {
  return (
    <div className="space-y-8" aria-busy="true" aria-label="Loading product">
      <Skeleton className="h-4 w-28" />
      <div className="space-y-3">
        <Skeleton className="h-3 w-20" />
        <Skeleton className="h-9 w-72 max-w-full" />
        <Skeleton className="h-4 w-40" />
      </div>
      <div className="grid gap-x-6 sm:grid-cols-2 lg:grid-cols-3">
        {[0, 1, 2, 3, 4, 5].map((item) => (
          <div key={item} className="border-t border-slate-200 py-5">
            <Skeleton className="h-3 w-20" />
            <Skeleton className="mt-3 h-5 w-32" />
          </div>
        ))}
      </div>
    </div>
  )
}

function NotFound({ message }) {
  return (
    <div className="flex flex-col items-start gap-4">
      <Link
        to="/products"
        className="btn-motion inline-flex items-center gap-1.5 rounded-lg text-sm font-medium text-slate-500 hover:text-navy-950"
      >
        <ArrowLeft className="size-4" aria-hidden="true" />
        Back to products
      </Link>
      <div className="flex flex-col items-start gap-2 py-10">
        <span className="grid size-11 place-items-center rounded-full bg-slate-100 text-slate-500">
          <Package className="size-5" aria-hidden="true" />
        </span>
        <p className="mt-1 text-sm font-medium text-navy-950">
          Product not found
        </p>
        <p className="max-w-sm text-sm leading-relaxed text-slate-500">
          {message ||
            'This product does not exist or was removed from the catalog.'}
        </p>
      </div>
    </div>
  )
}

export default function ProductDetail() {
  const { productId } = useParams()
  const navigate = useNavigate()
  const { isAdmin } = useAuth()
  const { toast } = useToast()
  const parsedId = Number(productId)
  const validId = Number.isInteger(parsedId) && parsedId > 0

  const [dialogInstance, setDialogInstance] = useState(0)
  const [editOpen, setEditOpen] = useState(false)
  const [deleteOpen, setDeleteOpen] = useState(false)

  const { data, loading, error, reload } = useApiResource(
    async (signal) => {
      const product = await getProduct(parsedId, { signal })
      const [category, supplier] = await Promise.all([
        product.category_id
          ? getCategory(product.category_id, { signal }).catch(() => null)
          : Promise.resolve(null),
        product.supplier_id
          ? getSupplier(product.supplier_id, { signal }).catch(() => null)
          : Promise.resolve(null),
      ])
      return { product, category, supplier }
    },
    `product-${parsedId}`,
    { enabled: validId },
  )

  const { data: lookups } = useApiResource(
    async (signal) => {
      const [categories, suppliers] = await Promise.all([
        getCategories({ signal }),
        getSuppliers({ pageSize: 100, signal }),
      ])
      return { categories, suppliers: suppliers.items }
    },
    'product-lookups',
    { enabled: isAdmin && validId },
  )

  const product = data?.product || null
  const category = data?.category || null
  const supplier = data?.supplier || null

  const categoryOptions = useMemo(() => {
    const list = lookups?.categories || []
    if (!category) return list
    return list.some((item) => item.id === category.id)
      ? list
      : [category, ...list]
  }, [lookups, category])

  const supplierOptions = useMemo(() => {
    const list = lookups?.suppliers || []
    if (!supplier) return list
    return list.some((item) => item.id === supplier.id)
      ? list
      : [supplier, ...list]
  }, [lookups, supplier])

  const handleSaved = (saved) => {
    setEditOpen(false)
    toast({
      tone: 'success',
      title: 'Product updated',
      message: `Details for ${saved.name} were saved.`,
    })
    reload()
  }

  const handleDeleted = (deleted) => {
    setDeleteOpen(false)
    toast({
      tone: 'success',
      title: 'Product deleted',
      message: `${deleted.name} was removed from the catalog.`,
    })
    navigate('/products', { replace: true })
  }

  if (!validId) {
    return <NotFound />
  }

  if (loading) {
    return <DetailSkeleton />
  }

  if (error) {
    if (error.status === 404) {
      return <NotFound message="This product does not exist or was removed from the catalog." />
    }
    return (
      <div className="space-y-5">
        <Link
          to="/products"
          className="btn-motion inline-flex items-center gap-1.5 rounded-lg text-sm font-medium text-slate-500 hover:text-navy-950"
        >
          <ArrowLeft className="size-4" aria-hidden="true" />
          Back to products
        </Link>
        <div
          role="alert"
          className="flex flex-col items-start gap-3 rounded-lg bg-rose-50 px-5 py-5 text-rose-700 ring-1 ring-inset ring-rose-100"
        >
          <p className="flex items-start gap-2 text-sm">
            <CircleAlert className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
            {getApiErrorMessage(error, 'Could not load this product.')}
          </p>
          <button
            type="button"
            onClick={() => reload()}
            className="btn-motion rounded-lg bg-white px-3 py-1.5 text-sm font-medium text-rose-700 ring-1 ring-inset ring-rose-200 hover:bg-rose-100"
          >
            Try again
          </button>
        </div>
      </div>
    )
  }

  if (!product) {
    return <NotFound />
  }

  return (
    <div className="space-y-8">
      <Link
        to="/products"
        className="btn-motion inline-flex items-center gap-1.5 rounded-lg text-sm font-medium text-slate-500 hover:text-navy-950"
      >
        <ArrowLeft className="size-4" aria-hidden="true" />
        Back to products
      </Link>

      <header className="stagger-item flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
        <div className="min-w-0">
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-indigo-600">
            Inventory
          </p>
          <h1 className="mt-2 break-words text-3xl font-semibold tracking-tight text-navy-950 sm:text-[2.1rem]">
            {product.name}
          </h1>
          <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-2">
            <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-semibold tracking-wide text-slate-600">
              SKU {product.sku}
            </span>
            <ProductStatusBadge product={product} />
          </div>
        </div>
        {isAdmin && (
          <div className="flex shrink-0 flex-wrap gap-2 self-start sm:self-auto">
            <button
              type="button"
              onClick={() => {
                setDialogInstance((current) => current + 1)
                setEditOpen(true)
              }}
              className={primaryButton}
            >
              <Pencil className="size-4" aria-hidden="true" />
              Edit product
            </button>
            <button
              type="button"
              onClick={() => {
                setDialogInstance((current) => current + 1)
                setDeleteOpen(true)
              }}
              className={dangerOutlineButton}
            >
              <Trash2 className="size-4" aria-hidden="true" />
              Delete
            </button>
          </div>
        )}
      </header>

      {/* Product facts */}
      <section className="stagger-item" style={{ '--stagger-index': 1 }}>
        <dl className="grid gap-x-6 sm:grid-cols-2 lg:grid-cols-3">
          <DetailItem label="Category">
            <span className="break-words">
              {product.category_id
                ? category?.name || `Category #${product.category_id}`
                : 'Uncategorized'}
            </span>
          </DetailItem>
          <DetailItem label="Supplier">
            <span className="break-words">
              {product.supplier_id
                ? supplier?.name || `Supplier #${product.supplier_id}`
                : 'No supplier'}
            </span>
          </DetailItem>
          <DetailItem label="Unit price">
            <span className="tabular-nums">
              {formatCurrencyINR(product.unit_price)}
            </span>
          </DetailItem>
          <DetailItem label="Current stock">
            <span className="tabular-nums">
              {formatNumber(product.quantity_on_hand)} units
            </span>
          </DetailItem>
          <DetailItem label="Reorder level">
            <span className="tabular-nums">
              {formatNumber(product.reorder_level)} units
            </span>
          </DetailItem>
          <DetailItem label="Stock status">
            <ProductStatusBadge product={product} />
          </DetailItem>
        </dl>
      </section>

      {/* Description */}
      <section
        className="stagger-item border-t border-slate-200 pt-6"
        style={{ '--stagger-index': 2 }}
      >
        <h2 className="text-sm font-semibold tracking-tight text-navy-950">
          Description
        </h2>
        {product.description ? (
          <p className="mt-2 max-w-3xl whitespace-pre-line text-sm leading-relaxed text-slate-600">
            {product.description}
          </p>
        ) : (
          <p className="mt-2 text-sm text-slate-500">
            No description added for this product.
          </p>
        )}
      </section>

      {/* Record details */}
      <section
        className="stagger-item border-t border-slate-200 pt-6"
        style={{ '--stagger-index': 3 }}
      >
        <h2 className="text-sm font-semibold tracking-tight text-navy-950">
          Record
        </h2>
        <dl className="mt-3 flex flex-wrap gap-x-10 gap-y-3 text-sm">
          <div>
            <dt className="text-xs text-slate-400">Created</dt>
            <dd className="mt-0.5 tabular-nums text-slate-600">
              {formatDateTime(product.created_at)}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-slate-400">Last updated</dt>
            <dd className="mt-0.5 tabular-nums text-slate-600">
              {formatDateTime(product.updated_at)}
            </dd>
          </div>
        </dl>
        <p className="mt-4 text-xs leading-relaxed text-slate-500">
          Quantity on hand changes only through stock in and stock out
          movements. It cannot be edited on this page.
        </p>
      </section>

      {isAdmin && (
        <>
          <ProductFormModal
            key={`edit-${dialogInstance}`}
            open={editOpen}
            mode="edit"
            product={product}
            categories={categoryOptions}
            suppliers={supplierOptions}
            onClose={() => setEditOpen(false)}
            onSaved={handleSaved}
          />
          <DeleteProductModal
            key={`delete-${dialogInstance}`}
            open={deleteOpen}
            product={product}
            onClose={() => setDeleteOpen(false)}
            onDeleted={handleDeleted}
          />
        </>
      )}
    </div>
  )
}
