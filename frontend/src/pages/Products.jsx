import {
  ChevronLeft,
  ChevronRight,
  Ellipsis,
  Eye,
  Package,
  PackagePlus,
  Pencil,
  Search,
  Trash2,
  X,
} from 'lucide-react'
import { useEffect, useId, useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth/useAuth.js'
import DeleteProductModal from '../components/products/DeleteProductModal.jsx'
import ProductFormModal from '../components/products/ProductFormModal.jsx'
import ProductStatusBadge from '../components/products/ProductStatusBadge.jsx'
import { Dropdown, DropdownItem } from '../components/ui/Dropdown.jsx'
import { Skeleton } from '../components/ui/Skeleton.jsx'
import { useApiResource } from '../hooks/useApiResource.js'
import { useToast } from '../hooks/useToast.js'
import {
  getApiErrorMessage,
  getCategories,
  getProducts,
  getSuppliers,
} from '../lib/api.js'
import { formatCurrencyINR, formatNumber } from '../lib/format.js'

const PAGE_SIZE = 10

const primaryButton =
  'btn-motion inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm shadow-indigo-600/20 hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50'
const pagerButton =
  'btn-motion inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-sm font-medium text-slate-600 hover:bg-slate-100 hover:text-navy-950 disabled:cursor-not-allowed disabled:opacity-40'

function ProductListSkeleton() {
  return (
    <div className="divide-y divide-slate-200/70" aria-hidden="true">
      {[0, 1, 2, 3, 4].map((row) => (
        <div key={row} className="flex items-center gap-4 py-4">
          <div className="flex-1 space-y-2">
            <Skeleton className="h-3.5 w-44 max-w-[55%]" />
            <Skeleton className="h-3 w-64 max-w-[80%]" />
          </div>
          <Skeleton className="hidden h-5 w-16 rounded-full sm:block" />
          <Skeleton className="hidden h-3 w-12 lg:block" />
        </div>
      ))}
    </div>
  )
}

function LookupValue({ loading, name, fallback }) {
  if (loading) return <span className="text-slate-400">…</span>
  return <>{name || fallback}</>
}

export default function Products() {
  const { isAdmin } = useAuth()
  const { toast } = useToast()
  const navigate = useNavigate()
  const searchId = useId()
  const categoryId = useId()

  const [searchInput, setSearchInput] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [categoryFilter, setCategoryFilter] = useState('')
  const [page, setPage] = useState(1)
  const [openMenuId, setOpenMenuId] = useState(null)
  const [dialogInstance, setDialogInstance] = useState(0)

  const [createOpen, setCreateOpen] = useState(false)
  const [editOpen, setEditOpen] = useState(false)
  const [editTarget, setEditTarget] = useState(null)
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState(null)

  // Wait for typing to pause before sending a search request.
  useEffect(() => {
    const next = searchInput.trim()
    if (next === debouncedSearch) return undefined
    const timer = window.setTimeout(() => {
      setDebouncedSearch(next)
      setPage(1)
      setOpenMenuId(null)
    }, 350)
    return () => window.clearTimeout(timer)
  }, [searchInput, debouncedSearch])

  const {
    data: lookups,
    loading: lookupsLoading,
    error: lookupsError,
    reload: reloadLookups,
  } = useApiResource(
    async (signal) => {
      const [categories, suppliers] = await Promise.all([
        getCategories({ signal }),
        getSuppliers({ pageSize: 100, signal }),
      ])
      return { categories, suppliers: suppliers.items }
    },
    'product-lookups',
  )

  const categories = useMemo(() => lookups?.categories || [], [lookups])
  const suppliers = useMemo(() => lookups?.suppliers || [], [lookups])
  const categoryMap = useMemo(
    () => new Map(categories.map((category) => [category.id, category.name])),
    [categories],
  )
  const supplierMap = useMemo(
    () => new Map(suppliers.map((supplier) => [supplier.id, supplier.name])),
    [suppliers],
  )

  const hasAppliedFilters = Boolean(debouncedSearch || categoryFilter)
  const showClearFilters = Boolean(searchInput || categoryFilter)

  const { data, loading, error, reload } = useApiResource(
    async (signal) => {
      const result = await getProducts({
        page,
        pageSize: PAGE_SIZE,
        search: debouncedSearch || undefined,
        categoryId: categoryFilter || undefined,
        signal,
      })
      const lastPage = Math.max(1, result.pages || 0)
      if (!signal?.aborted && page > lastPage) {
        setPage(lastPage)
      }
      return result
    },
    `products-${page}-${debouncedSearch}-${categoryFilter}`,
  )

  const refreshList = () => {
    // A filtered list can lose rows after a change. Return to the first page
    // so the user never lands on an empty page.
    if (hasAppliedFilters && page > 1) setPage(1)
    reload()
  }

  const clearFilters = () => {
    setSearchInput('')
    setDebouncedSearch('')
    setCategoryFilter('')
    setPage(1)
    setOpenMenuId(null)
  }

  const openCreate = () => {
    setDialogInstance((current) => current + 1)
    setCreateOpen(true)
  }

  const openEdit = (product) => {
    setOpenMenuId(null)
    setDialogInstance((current) => current + 1)
    setEditTarget(product)
    setEditOpen(true)
  }

  const openDelete = (product) => {
    setOpenMenuId(null)
    setDialogInstance((current) => current + 1)
    setDeleteTarget(product)
    setDeleteOpen(true)
  }

  const handleCreated = (product) => {
    setCreateOpen(false)
    toast({
      tone: 'success',
      title: 'Product created',
      message: `${product.name} was added with zero stock.`,
    })
    refreshList()
  }

  const handleSaved = (product) => {
    setEditOpen(false)
    toast({
      tone: 'success',
      title: 'Product updated',
      message: `Details for ${product.name} were saved.`,
    })
    refreshList()
  }

  const handleDeleted = (product) => {
    setDeleteOpen(false)
    toast({
      tone: 'success',
      title: 'Product deleted',
      message: `${product.name} was removed from the catalog.`,
    })
    if (page > 1 && data && data.items.length === 1) {
      setPage((current) => Math.max(1, current - 1))
    } else {
      refreshList()
    }
  }

  const errorMessage = error
    ? getApiErrorMessage(error, 'Could not load products.')
    : ''

  const totalPages = data?.pages || 0
  const lastValidPage = Math.max(1, totalPages)
  const outOfRange = Boolean(data) && page > lastValidPage

  const start =
    data && data.total > 0 && data.items.length > 0
      ? (data.page - 1) * data.page_size + 1
      : 0
  const end =
    data && data.total > 0 && data.items.length > 0
      ? Math.min(data.page * data.page_size, data.total)
      : 0

  const categoryLabel = (product) => {
    if (!product.category_id) return 'Uncategorized'
    return categoryMap.get(product.category_id) || `Category #${product.category_id}`
  }

  const supplierLabel = (product) => {
    if (!product.supplier_id) return 'No supplier'
    return supplierMap.get(product.supplier_id) || `Supplier #${product.supplier_id}`
  }

  return (
    <div className="space-y-8">
      <header className="stagger-item flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-indigo-600">
            Inventory
          </p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight text-navy-950 sm:text-[2.1rem]">
            Products
          </h1>
          <p className="mt-2 max-w-2xl text-[15px] leading-relaxed text-slate-500">
            Browse the product catalog, check stock health and keep product
            details up to date.
          </p>
        </div>
        {isAdmin && (
          <button
            type="button"
            onClick={openCreate}
            className={`${primaryButton} shrink-0 self-start sm:self-auto`}
          >
            <PackagePlus className="size-4" aria-hidden="true" />
            Add product
          </button>
        )}
      </header>

      {/* Search and filters */}
      <section className="stagger-item" style={{ '--stagger-index': 1 }}>
        <div className="flex flex-col gap-3 border-y border-slate-200 py-4 sm:flex-row sm:flex-wrap sm:items-center">
          <div className="relative min-w-0 flex-1 sm:min-w-60">
            <label htmlFor={searchId} className="sr-only">
              Search products by name or SKU
            </label>
            <Search
              className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-400"
              aria-hidden="true"
            />
            <input
              id={searchId}
              type="search"
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
              placeholder="Search by name or SKU"
              className="w-full rounded-lg border border-slate-200 bg-white py-2 pl-9 pr-9 text-sm text-navy-950 transition placeholder:text-slate-400 focus:border-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
            />
            {searchInput && (
              <button
                type="button"
                onClick={() => setSearchInput('')}
                className="btn-motion absolute right-2 top-1/2 grid size-7 -translate-y-1/2 place-items-center rounded-md text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                aria-label="Clear search"
              >
                <X className="size-3.5" />
              </button>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <label htmlFor={categoryId} className="sr-only">
              Filter by category
            </label>
            <select
              id={categoryId}
              value={categoryFilter}
              onChange={(event) => {
                setCategoryFilter(event.target.value)
                setPage(1)
                setOpenMenuId(null)
              }}
              className="max-w-56 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 transition focus:border-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
            >
              <option value="">All categories</option>
              {categories.map((category) => (
                <option key={category.id} value={String(category.id)}>
                  {category.name}
                </option>
              ))}
              {categoryFilter &&
                !categories.some(
                  (category) => String(category.id) === categoryFilter,
                ) && (
                  <option value={categoryFilter}>
                    Category #{categoryFilter}
                  </option>
                )}
            </select>

            {showClearFilters && (
              <button
                type="button"
                onClick={clearFilters}
                className="btn-motion rounded-lg px-2.5 py-2 text-sm font-medium text-indigo-600 hover:bg-indigo-50 hover:text-indigo-700"
              >
                Clear filters
              </button>
            )}
          </div>
        </div>
        {lookupsError && (
          <p className="mt-2 flex flex-wrap items-center gap-2 text-xs text-slate-500">
            Could not load category and supplier names.
            <button
              type="button"
              onClick={() => reloadLookups()}
              className="btn-motion font-medium text-indigo-600 hover:text-indigo-700"
            >
              Try again
            </button>
          </p>
        )}
      </section>

      {/* Product list */}
      <section className="stagger-item" style={{ '--stagger-index': 2 }}>
        {loading || (outOfRange && data.total > 0 && data.items.length === 0) ? (
          <div aria-busy="true" aria-label="Loading products">
            <ProductListSkeleton />
          </div>
        ) : error ? (
          <div
            role="alert"
            className="flex flex-col items-start gap-3 rounded-lg bg-rose-50 px-5 py-5 text-rose-700 ring-1 ring-inset ring-rose-100"
          >
            <p className="text-sm">{errorMessage}</p>
            <button
              type="button"
              onClick={() => reload()}
              className="btn-motion rounded-lg bg-white px-3 py-1.5 text-sm font-medium text-rose-700 ring-1 ring-inset ring-rose-200 hover:bg-rose-100"
            >
              Try again
            </button>
          </div>
        ) : !data || data.items.length === 0 ? (
          <div className="flex flex-col items-center justify-center gap-2 py-16 text-center">
            <span className="grid size-11 place-items-center rounded-full bg-slate-100 text-slate-500">
              <Package className="size-5" aria-hidden="true" />
            </span>
            <p className="mt-1 text-sm font-medium text-navy-950">
              {hasAppliedFilters
                ? 'No products match these filters'
                : 'No products yet'}
            </p>
            <p className="max-w-sm text-sm leading-relaxed text-slate-500">
              {hasAppliedFilters
                ? 'Try a different search or clear the filters to see all products.'
                : isAdmin
                  ? 'Add the first product with the button above.'
                  : 'Products added by an administrator will appear here.'}
            </p>
            {hasAppliedFilters && (
              <button
                type="button"
                onClick={clearFilters}
                className="btn-motion mt-2 rounded-lg px-3 py-2 text-sm font-medium text-indigo-600 hover:bg-indigo-50 hover:text-indigo-700"
              >
                Clear filters
              </button>
            )}
          </div>
        ) : (
          <>
            <div
              className="hidden grid-cols-[minmax(0,1.4fr)_minmax(0,0.8fr)_minmax(0,0.9fr)_minmax(0,1fr)_7rem_4.5rem_4.5rem_6.5rem_2.5rem] gap-3 border-b border-slate-200 px-1 pb-2.5 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-400 xl:grid"
              aria-hidden="true"
            >
              <span>Product</span>
              <span>SKU</span>
              <span>Category</span>
              <span>Supplier</span>
              <span>Unit price</span>
              <span>In stock</span>
              <span>Reorder</span>
              <span>Status</span>
              <span />
            </div>

            <ul className="divide-y divide-slate-200/70">
              {data.items.map((product, index) => {
                const menuOpen = openMenuId === product.id
                const inStock = Number(product.quantity_on_hand) || 0
                const reorder = Number(product.reorder_level) || 0
                return (
                  <li
                    key={product.id}
                    className="table-row-enter grid grid-cols-[minmax(0,1fr)_auto] items-start gap-x-4 gap-y-2 py-4 xl:grid-cols-[minmax(0,1.4fr)_minmax(0,0.8fr)_minmax(0,0.9fr)_minmax(0,1fr)_7rem_4.5rem_4.5rem_6.5rem_2.5rem] xl:items-center xl:gap-3"
                    style={{ '--row-index': index }}
                  >
                    {/* Product name and mobile details */}
                    <div className="min-w-0">
                      <Link
                        to={`/products/${product.id}`}
                        className="inline-block max-w-full truncate text-sm font-semibold tracking-tight text-navy-950 transition-colors hover:text-indigo-600"
                      >
                        {product.name}
                      </Link>

                      <dl className="mt-2.5 grid grid-cols-2 gap-x-4 gap-y-2 text-xs sm:grid-cols-3 xl:hidden">
                        <div className="min-w-0">
                          <dt className="text-slate-400">SKU</dt>
                          <dd className="mt-0.5 truncate font-medium text-slate-700">
                            {product.sku}
                          </dd>
                        </div>
                        <div className="min-w-0">
                          <dt className="text-slate-400">Category</dt>
                          <dd className="mt-0.5 truncate text-slate-700">
                            <LookupValue
                              loading={lookupsLoading}
                              name={categoryLabel(product)}
                              fallback="Uncategorized"
                            />
                          </dd>
                        </div>
                        <div className="min-w-0">
                          <dt className="text-slate-400">Supplier</dt>
                          <dd className="mt-0.5 truncate text-slate-700">
                            <LookupValue
                              loading={lookupsLoading}
                              name={supplierLabel(product)}
                              fallback="No supplier"
                            />
                          </dd>
                        </div>
                        <div className="min-w-0">
                          <dt className="text-slate-400">Unit price</dt>
                          <dd className="mt-0.5 tabular-nums text-slate-700">
                            {formatCurrencyINR(product.unit_price)}
                          </dd>
                        </div>
                        <div className="min-w-0">
                          <dt className="text-slate-400">In stock</dt>
                          <dd className="mt-0.5 tabular-nums text-slate-700">
                            {formatNumber(inStock)}
                          </dd>
                        </div>
                        <div className="min-w-0">
                          <dt className="text-slate-400">Reorder level</dt>
                          <dd className="mt-0.5 tabular-nums text-slate-700">
                            {formatNumber(reorder)}
                          </dd>
                        </div>
                      </dl>
                      <div className="mt-2 xl:hidden">
                        <ProductStatusBadge product={product} />
                      </div>
                    </div>

                    {/* Desktop columns */}
                    <p className="hidden truncate text-sm text-slate-600 xl:block">
                      {product.sku}
                    </p>
                    <p className="hidden truncate text-sm text-slate-600 xl:block">
                      <LookupValue
                        loading={lookupsLoading}
                        name={categoryLabel(product)}
                        fallback="Uncategorized"
                      />
                    </p>
                    <p className="hidden truncate text-sm text-slate-600 xl:block">
                      <LookupValue
                        loading={lookupsLoading}
                        name={supplierLabel(product)}
                        fallback="No supplier"
                      />
                    </p>
                    <p className="hidden truncate text-sm tabular-nums text-slate-600 xl:block">
                      {formatCurrencyINR(product.unit_price)}
                    </p>
                    <p className="hidden text-sm tabular-nums text-slate-600 xl:block">
                      {formatNumber(inStock)}
                    </p>
                    <p className="hidden text-sm tabular-nums text-slate-600 xl:block">
                      {formatNumber(reorder)}
                    </p>
                    <div className="hidden xl:block">
                      <ProductStatusBadge product={product} />
                    </div>

                    {/* Row actions */}
                    <div className="col-start-2 row-start-1 justify-self-end xl:col-start-9">
                      {isAdmin ? (
                        <Dropdown
                          open={menuOpen}
                          onClose={() => setOpenMenuId(null)}
                          align="right"
                          trigger={
                            <button
                              type="button"
                              onClick={() =>
                                setOpenMenuId(menuOpen ? null : product.id)
                              }
                              aria-haspopup="menu"
                              aria-expanded={menuOpen}
                              aria-label={`Actions for ${product.name}`}
                              className="btn-motion grid size-9 place-items-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-navy-950"
                            >
                              <Ellipsis className="size-4" />
                            </button>
                          }
                        >
                          <DropdownItem
                            icon={Eye}
                            onClick={() => {
                              setOpenMenuId(null)
                              navigate(`/products/${product.id}`)
                            }}
                          >
                            View details
                          </DropdownItem>
                          <DropdownItem
                            icon={Pencil}
                            onClick={() => openEdit(product)}
                          >
                            Edit product
                          </DropdownItem>
                          <DropdownItem
                            icon={Trash2}
                            tone="danger"
                            onClick={() => openDelete(product)}
                          >
                            Delete product
                          </DropdownItem>
                        </Dropdown>
                      ) : (
                        <Link
                          to={`/products/${product.id}`}
                          aria-label={`View ${product.name}`}
                          className="btn-motion grid size-9 place-items-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-navy-950"
                        >
                          <ChevronRight className="size-4" aria-hidden="true" />
                        </Link>
                      )}
                    </div>
                  </li>
                )
              })}
            </ul>

            <div className="flex flex-col gap-3 border-t border-slate-200 pt-4 sm:flex-row sm:items-center sm:justify-between">
              <p className="text-xs text-slate-500">
                Showing{' '}
                <span className="font-medium tabular-nums text-slate-700">
                  {formatNumber(start)}–{formatNumber(end)}
                </span>{' '}
                of{' '}
                <span className="font-medium tabular-nums text-slate-700">
                  {formatNumber(data.total)}
                </span>{' '}
                {data.total === 1 ? 'product' : 'products'}
              </p>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={() => {
                    setOpenMenuId(null)
                    setPage((current) => Math.max(1, current - 1))
                  }}
                  disabled={loading || page <= 1}
                  className={pagerButton}
                >
                  <ChevronLeft className="size-4" aria-hidden="true" />
                  Previous
                </button>
                <span className="px-2 text-xs tabular-nums text-slate-500">
                  Page {data.page} of {Math.max(1, data.pages)}
                </span>
                <button
                  type="button"
                  onClick={() => {
                    setOpenMenuId(null)
                    setPage((current) => Math.min(lastValidPage, current + 1))
                  }}
                  disabled={loading || page >= lastValidPage}
                  className={pagerButton}
                >
                  Next
                  <ChevronRight className="size-4" aria-hidden="true" />
                </button>
              </div>
            </div>
          </>
        )}
      </section>

      {isAdmin && (
        <>
          <ProductFormModal
            key={`create-${dialogInstance}`}
            open={createOpen}
            mode="create"
            categories={categories}
            suppliers={suppliers}
            onClose={() => setCreateOpen(false)}
            onSaved={handleCreated}
          />
          <ProductFormModal
            key={`edit-${dialogInstance}`}
            open={editOpen}
            mode="edit"
            product={editTarget}
            categories={categories}
            suppliers={suppliers}
            onClose={() => setEditOpen(false)}
            onSaved={handleSaved}
          />
          <DeleteProductModal
            key={`delete-${dialogInstance}`}
            open={deleteOpen}
            product={deleteTarget}
            onClose={() => setDeleteOpen(false)}
            onDeleted={handleDeleted}
          />
        </>
      )}
    </div>
  )
}
