import {
  ArrowDownToLine,
  ArrowLeftRight,
  ArrowUpFromLine,
  ChevronLeft,
  ChevronRight,
  CircleCheck,
  Search,
} from 'lucide-react'
import { useId, useState } from 'react'
import { useAuth } from '../auth/useAuth.js'
import { getStockStatus } from '../components/products/productHelpers.js'
import StockChangeModal from '../components/stock/StockChangeModal.jsx'
import { Skeleton } from '../components/ui/Skeleton.jsx'
import { useApiResource } from '../hooks/useApiResource.js'
import { useToast } from '../hooks/useToast.js'
import {
  getApiErrorMessage,
  getLowStock,
  getProducts,
  getStockMovements,
} from '../lib/api.js'
import { formatDateTime, formatNumber } from '../lib/format.js'

const MOVEMENTS_PAGE_SIZE = 10
const LOW_STOCK_PAGE_SIZE = 5
const PRODUCT_LOOKUP_SIZE = 100

const stockInButton =
  'btn-motion inline-flex items-center justify-center gap-2 rounded-lg bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white shadow-sm shadow-emerald-900/15 hover:bg-emerald-600 disabled:cursor-not-allowed disabled:opacity-50'
const stockOutButton =
  'btn-motion inline-flex items-center justify-center gap-2 rounded-lg bg-rose-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm shadow-rose-600/20 hover:bg-rose-500 disabled:cursor-not-allowed disabled:opacity-50'
const pagerButton =
  'btn-motion inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-sm font-medium text-slate-600 hover:bg-slate-100 hover:text-navy-950 disabled:cursor-not-allowed disabled:opacity-40'
const filterInputClass =
  'rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 transition focus:border-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/20'

const lowHeaderGrid =
  'hidden grid-cols-[minmax(0,1.6fr)_8.5rem_7rem_8rem] gap-4 border-b border-slate-200 px-1 pb-2.5 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-400 xl:grid'
const lowRowGrid =
  'grid grid-cols-1 gap-y-2 py-4 xl:grid-cols-[minmax(0,1.6fr)_8.5rem_7rem_8rem] xl:items-center xl:gap-4'
const movementHeaderGrid =
  'hidden grid-cols-[minmax(0,1.35fr)_7rem_4.5rem_minmax(0,0.85fr)_minmax(0,1fr)_minmax(0,0.9fr)_10.5rem] gap-4 border-b border-slate-200 px-1 pb-2.5 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-400 xl:grid'
const movementRowGrid =
  'grid grid-cols-1 gap-y-3 py-5 xl:grid-cols-[minmax(0,1.35fr)_7rem_4.5rem_minmax(0,0.85fr)_minmax(0,1fr)_minmax(0,0.9fr)_10.5rem] xl:items-center xl:gap-4 xl:py-4'

function LowStockSkeleton() {
  return (
    <div className="divide-y divide-slate-200/70" aria-hidden="true">
      {[0, 1, 2].map((row) => (
        <div key={row} className="flex items-center gap-4 py-4">
          <div className="flex-1 space-y-2">
            <Skeleton className="h-3.5 w-44 max-w-[55%]" />
            <Skeleton className="h-3 w-24 max-w-[35%]" />
          </div>
          <Skeleton className="hidden h-6 w-24 rounded-full sm:block" />
          <Skeleton className="hidden h-3 w-10 sm:block" />
        </div>
      ))}
    </div>
  )
}

function MovementSkeleton() {
  return (
    <div className="divide-y divide-slate-200/70" aria-hidden="true">
      {[0, 1, 2, 3, 4].map((row) => (
        <div key={row} className="flex items-start gap-4 py-5 xl:items-center xl:py-4">
          <div className="flex-1 space-y-2.5">
            <Skeleton className="h-3.5 w-44 max-w-[50%]" />
            <Skeleton className="h-3 w-28 max-w-[35%]" />
          </div>
          <Skeleton className="hidden h-6 w-24 rounded-full xl:block" />
          <Skeleton className="hidden h-3 w-20 xl:block" />
          <Skeleton className="hidden h-3 w-24 xl:block" />
        </div>
      ))}
    </div>
  )
}

function StockStateBadge({ product }) {
  const status = getStockStatus(product)
  const tone =
    status.key === 'out'
      ? 'bg-rose-50 text-rose-700 ring-rose-100'
      : 'bg-amber-50 text-amber-800 ring-amber-100'
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ring-1 ring-inset ${tone}`}
    >
      <span
        className={`size-1.5 rounded-full ${status.dotClass}`}
        aria-hidden="true"
      />
      {status.label}
    </span>
  )
}

function MovementTypeBadge({ type }) {
  const isStockIn = type === 'STOCK_IN'
  const Icon = isStockIn ? ArrowDownToLine : ArrowUpFromLine
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ring-1 ring-inset ${
        isStockIn
          ? 'bg-emerald-50 text-emerald-700 ring-emerald-100'
          : 'bg-rose-50 text-rose-700 ring-rose-100'
      }`}
    >
      <Icon className="size-3.5" aria-hidden="true" />
      {isStockIn ? 'Stock in' : 'Stock out'}
    </span>
  )
}

function QuantityValue({ movement, className = '' }) {
  const isStockIn = movement.movement_type === 'STOCK_IN'
  return (
    <span
      className={`font-semibold tabular-nums ${
        isStockIn ? 'text-emerald-700' : 'text-rose-700'
      } ${className}`}
    >
      {isStockIn ? '+' : '−'}
      {formatNumber(movement.quantity)}
    </span>
  )
}

export default function StockMovements() {
  const { isAdmin } = useAuth()
  const { toast } = useToast()
  const productFilterId = useId()
  const typeFilterId = useId()
  const startDateId = useId()
  const endDateId = useId()

  const [productFilter, setProductFilter] = useState('')
  const [typeFilter, setTypeFilter] = useState('')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [page, setPage] = useState(1)
  const [lowStockPage, setLowStockPage] = useState(1)
  const [stockDialog, setStockDialog] = useState(null)

  const {
    data: lookupData,
    error: lookupError,
    reload: reloadLookups,
  } = useApiResource(
    (signal) => getProducts({ page: 1, pageSize: PRODUCT_LOOKUP_SIZE, signal }),
    'stock-product-lookup',
  )
  const products = lookupData?.items || []

  const {
    data: lowData,
    loading: lowLoading,
    error: lowError,
    reload: reloadLowStock,
  } = useApiResource(
    async (signal) => {
      const result = await getLowStock({
        page: lowStockPage,
        pageSize: LOW_STOCK_PAGE_SIZE,
        signal,
      })
      const lastPage = Math.max(1, result.pages || 0)
      if (!signal?.aborted && lowStockPage > lastPage) {
        setLowStockPage(lastPage)
      }
      return result
    },
    `stock-low-stock-${lowStockPage}`,
  )

  const dateError =
    startDate && endDate && startDate > endDate
      ? 'Start date must not be after end date.'
      : ''
  const hasFilters = Boolean(productFilter || typeFilter || startDate || endDate)

  const {
    data,
    loading,
    error,
    reload,
  } = useApiResource(
    async (signal) => {
      if (dateError) {
        throw Object.assign(new Error(dateError), { status: 422 })
      }
      const result = await getStockMovements({
        page,
        pageSize: MOVEMENTS_PAGE_SIZE,
        productId: productFilter ? Number(productFilter) : undefined,
        movementType: typeFilter || undefined,
        startDate: startDate ? `${startDate}T00:00:00.000Z` : undefined,
        endDate: endDate ? `${endDate}T23:59:59.999Z` : undefined,
        signal,
      })
      const lastPage = Math.max(1, result.pages || 0)
      if (!signal?.aborted && page > lastPage) {
        setPage(lastPage)
      }
      return result
    },
    `stock-movements-${page}-${productFilter}-${typeFilter}-${startDate}-${endDate}`,
  )

  const clearFilters = () => {
    setProductFilter('')
    setTypeFilter('')
    setStartDate('')
    setEndDate('')
    setPage(1)
  }

  const resetDates = () => {
    setStartDate('')
    setEndDate('')
    setPage(1)
  }

  const handleRecorded = (movement, mode, product) => {
    const productName =
      movement?.product?.name || product?.name || 'the product'
    const quantity = Number(movement?.quantity) || 0
    setStockDialog(null)
    toast({
      tone: 'success',
      title: mode === 'in' ? 'Stock in recorded' : 'Stock out recorded',
      message:
        mode === 'in'
          ? `Stock increased by ${formatNumber(quantity)} units for ${productName}.`
          : `Stock decreased by ${formatNumber(quantity)} units for ${productName}.`,
    })
    if (lowStockPage > 1) setLowStockPage(1)
    else reloadLowStock()
    if (page > 1) setPage(1)
    else reload()
  }

  const lowItems = lowData?.items || []
  const lowTotal = lowData?.total || 0
  const lowPages = lowData?.pages || 0
  const lowLastPage = Math.max(1, lowPages)
  const lowOutOfRange =
    Boolean(lowData) && lowStockPage > lowLastPage
  const lowStart =
    lowData && lowTotal > 0 && lowItems.length > 0
      ? (lowData.page - 1) * lowData.page_size + 1
      : 0
  const lowEnd =
    lowData && lowTotal > 0 && lowItems.length > 0
      ? Math.min(lowData.page * lowData.page_size, lowTotal)
      : 0

  const movements = data?.items || []
  const movementTotal = data?.total || 0
  const movementPages = data?.pages || 0
  const movementLastPage = Math.max(1, movementPages)
  const movementOutOfRange =
    Boolean(data) && page > movementLastPage
  const movementStart =
    data && movementTotal > 0 && movements.length > 0
      ? (data.page - 1) * data.page_size + 1
      : 0
  const movementEnd =
    data && movementTotal > 0 && movements.length > 0
      ? Math.min(data.page * data.page_size, movementTotal)
      : 0

  const lowErrorMessage = lowError
    ? getApiErrorMessage(lowError, 'Could not load low-stock products.')
    : ''
  const movementErrorMessage = error
    ? getApiErrorMessage(error, 'Could not load stock movements.')
    : ''

  return (
    <div className="space-y-9">
      <header className="stagger-item flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-indigo-600">
            Inventory
          </p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight text-navy-950 sm:text-[2.1rem]">
            Stock operations
          </h1>
          <p className="mt-2 max-w-2xl text-[15px] leading-relaxed text-slate-500">
            Record stock in and stock out, review movement history and track
            products at or below their reorder level.
          </p>
          {!isAdmin && (
            <p className="mt-2 text-xs text-slate-400">
              Only administrators can record stock changes. Movement history
              and low-stock data are read-only for your role.
            </p>
          )}
        </div>
        {isAdmin && (
          <div className="flex shrink-0 flex-wrap items-center gap-2.5 self-start lg:self-auto">
            <button
              type="button"
              onClick={() => setStockDialog('in')}
              className={stockInButton}
            >
              <ArrowDownToLine className="size-4" aria-hidden="true" />
              Stock in
            </button>
            <button
              type="button"
              onClick={() => setStockDialog('out')}
              className={stockOutButton}
            >
              <ArrowUpFromLine className="size-4" aria-hidden="true" />
              Stock out
            </button>
          </div>
        )}
      </header>

      {/* Low-stock inventory */}
      <section
        className="stagger-item"
        style={{ '--stagger-index': 1 }}
        aria-labelledby="low-stock-heading"
      >
        <div className="flex flex-col gap-1.5 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h2
              id="low-stock-heading"
              className="text-lg font-semibold tracking-tight text-navy-950"
            >
              Low-stock inventory
            </h2>
            <p className="mt-1 max-w-2xl text-sm leading-relaxed text-slate-500">
              Products at or below their reorder level, sorted by product
              name. Out-of-stock items have zero units available.
            </p>
          </div>
          {!lowLoading && !lowError && lowTotal > 0 && (
            <p className="shrink-0 text-xs text-slate-500">
              <span className="font-medium tabular-nums text-slate-700">
                {formatNumber(lowTotal)}
              </span>{' '}
              {lowTotal === 1 ? 'product needs' : 'products need'} attention
            </p>
          )}
        </div>

        <div className="mt-3">
          {lowLoading || (lowOutOfRange && lowTotal > 0 && lowItems.length === 0) ? (
            <div aria-busy="true" aria-label="Loading low-stock products">
              <LowStockSkeleton />
            </div>
          ) : lowError ? (
            <div
              role="alert"
              className="flex flex-col items-start gap-3 rounded-lg bg-rose-50 px-5 py-5 text-rose-700 ring-1 ring-inset ring-rose-100"
            >
              <p className="text-sm">{lowErrorMessage}</p>
              <button
                type="button"
                onClick={() => reloadLowStock()}
                className="btn-motion rounded-lg bg-white px-3 py-1.5 text-sm font-medium text-rose-700 ring-1 ring-inset ring-rose-200 hover:bg-rose-100"
              >
                Try again
              </button>
            </div>
          ) : lowItems.length === 0 ? (
            <div className="flex flex-col items-center justify-center gap-2 rounded-lg border-y border-slate-200 py-12 text-center">
              <span className="grid size-11 place-items-center rounded-full bg-emerald-50 text-emerald-700">
                <CircleCheck className="size-5" aria-hidden="true" />
              </span>
              <p className="mt-1 text-sm font-medium text-navy-950">
                All products have enough stock
              </p>
              <p className="max-w-sm text-sm leading-relaxed text-slate-500">
                No products are at or below their reorder level right now.
              </p>
            </div>
          ) : (
            <>
              <div className="border-y border-slate-200">
                <div className={lowHeaderGrid} aria-hidden="true">
                  <span>Product</span>
                  <span>Status</span>
                  <span>Available</span>
                  <span>Reorder level</span>
                </div>
                <ul className="divide-y divide-slate-200/70">
                  {lowItems.map((item, index) => {
                    const outOfStock = Number(item.quantity_on_hand) <= 0
                    return (
                      <li
                        key={item.id}
                        className={`table-row-enter ${lowRowGrid}`}
                        style={{ '--row-index': index }}
                      >
                        <div className="min-w-0">
                          <div className="flex items-start justify-between gap-3 xl:block">
                            <div className="min-w-0">
                              <p className="break-words text-sm font-semibold tracking-tight text-navy-950">
                                {item.name}
                              </p>
                              <p className="mt-0.5 text-xs font-medium uppercase tracking-wide text-slate-400">
                                {item.sku}
                              </p>
                            </div>
                            <div className="shrink-0 xl:hidden">
                              <StockStateBadge product={item} />
                            </div>
                          </div>
                          <dl className="mt-2.5 flex flex-wrap gap-x-6 gap-y-1.5 text-xs xl:hidden">
                            <div className="flex items-center gap-2">
                              <dt className="text-slate-400">Available</dt>
                              <dd
                                className={`font-semibold tabular-nums ${
                                  outOfStock
                                    ? 'text-rose-700'
                                    : 'text-amber-700'
                                }`}
                              >
                                {formatNumber(item.quantity_on_hand)}
                              </dd>
                            </div>
                            <div className="flex items-center gap-2">
                              <dt className="text-slate-400">Reorder level</dt>
                              <dd className="font-medium tabular-nums text-slate-700">
                                {formatNumber(item.reorder_level)}
                              </dd>
                            </div>
                          </dl>
                        </div>
                        <div className="hidden xl:block">
                          <StockStateBadge product={item} />
                        </div>
                        <p
                          className={`hidden text-sm font-semibold tabular-nums xl:block ${
                            outOfStock ? 'text-rose-700' : 'text-amber-700'
                          }`}
                        >
                          {formatNumber(item.quantity_on_hand)}
                        </p>
                        <p className="hidden text-sm tabular-nums text-slate-600 xl:block">
                          {formatNumber(item.reorder_level)}
                        </p>
                      </li>
                    )
                  })}
                </ul>
              </div>

              <div className="flex flex-col gap-3 pt-4 sm:flex-row sm:items-center sm:justify-between">
                <p className="text-xs text-slate-500">
                  Showing{' '}
                  <span className="font-medium tabular-nums text-slate-700">
                    {formatNumber(lowStart)}–{formatNumber(lowEnd)}
                  </span>{' '}
                  of{' '}
                  <span className="font-medium tabular-nums text-slate-700">
                    {formatNumber(lowTotal)}
                  </span>{' '}
                  {lowTotal === 1 ? 'low-stock product' : 'low-stock products'}
                </p>
                {lowPages > 1 && (
                  <div className="flex items-center gap-1 self-start sm:self-auto">
                    <button
                      type="button"
                      onClick={() =>
                        setLowStockPage((current) =>
                          Math.max(1, Math.min(lowLastPage, current - 1)),
                        )
                      }
                      disabled={lowStockPage <= 1}
                      className={pagerButton}
                      aria-label="Previous low-stock page"
                    >
                      <ChevronLeft className="size-4" aria-hidden="true" />
                      Previous
                    </button>
                    <span className="px-2 text-xs tabular-nums text-slate-500">
                      Page {formatNumber(lowStockPage)} of{' '}
                      {formatNumber(lowPages)}
                    </span>
                    <button
                      type="button"
                      onClick={() =>
                        setLowStockPage((current) =>
                          Math.min(lowPages, current + 1),
                        )
                      }
                      disabled={lowStockPage >= lowPages}
                      className={pagerButton}
                      aria-label="Next low-stock page"
                    >
                      Next
                      <ChevronRight className="size-4" aria-hidden="true" />
                    </button>
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      </section>

      {/* Movement history */}
      <section
        className="stagger-item"
        style={{ '--stagger-index': 2 }}
        aria-labelledby="movement-history-heading"
      >
        <div>
          <h2
            id="movement-history-heading"
            className="text-lg font-semibold tracking-tight text-navy-950"
          >
            Movement history
          </h2>
          <p className="mt-1 max-w-2xl text-sm leading-relaxed text-slate-500">
            Newest first. Every recorded stock change appears here and cannot
            be edited or deleted.
          </p>
        </div>

        <div className="mt-4 flex flex-col gap-2 border-y border-slate-200 py-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center">
            <div className="min-w-0 sm:w-60">
              <label htmlFor={productFilterId} className="sr-only">
                Filter by product
              </label>
              <select
                id={productFilterId}
                value={productFilter}
                onChange={(event) => {
                  setProductFilter(event.target.value)
                  setPage(1)
                }}
                className={`w-full ${filterInputClass}`}
              >
                <option value="">All products</option>
                {products.map((product) => (
                  <option key={product.id} value={String(product.id)}>
                    {product.name} ({product.sku})
                  </option>
                ))}
                {productFilter &&
                  !products.some(
                    (product) => String(product.id) === productFilter,
                  ) && (
                    <option value={productFilter}>
                      Product #{productFilter}
                    </option>
                  )}
              </select>
            </div>

            <div className="min-w-0 sm:w-40">
              <label htmlFor={typeFilterId} className="sr-only">
                Filter by movement type
              </label>
              <select
                id={typeFilterId}
                value={typeFilter}
                onChange={(event) => {
                  setTypeFilter(event.target.value)
                  setPage(1)
                }}
                className={`w-full ${filterInputClass}`}
              >
                <option value="">All types</option>
                <option value="STOCK_IN">Stock in</option>
                <option value="STOCK_OUT">Stock out</option>
              </select>
            </div>

            <div className="flex items-center gap-2">
              <label
                htmlFor={startDateId}
                className="text-xs font-medium text-slate-500"
              >
                From
              </label>
              <input
                id={startDateId}
                type="date"
                value={startDate}
                max={endDate || undefined}
                onChange={(event) => {
                  setStartDate(event.target.value)
                  setPage(1)
                }}
                className={filterInputClass}
              />
            </div>

            <div className="flex items-center gap-2">
              <label
                htmlFor={endDateId}
                className="text-xs font-medium text-slate-500"
              >
                To
              </label>
              <input
                id={endDateId}
                type="date"
                value={endDate}
                min={startDate || undefined}
                onChange={(event) => {
                  setEndDate(event.target.value)
                  setPage(1)
                }}
                className={filterInputClass}
              />
            </div>

            {hasFilters && (
              <button
                type="button"
                onClick={clearFilters}
                className="btn-motion self-start rounded-lg px-2.5 py-2 text-sm font-medium text-indigo-600 hover:bg-indigo-50 hover:text-indigo-700 sm:self-auto"
              >
                Clear filters
              </button>
            )}
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
            <p>Dates use UTC and include the whole selected day.</p>
            {lookupError && (
              <p className="flex flex-wrap items-center gap-1.5 text-rose-600">
                Could not load product options.
                <button
                  type="button"
                  onClick={() => reloadLookups()}
                  className="btn-motion font-medium text-indigo-600 hover:text-indigo-700"
                >
                  Try again
                </button>
              </p>
            )}
          </div>
        </div>

        <div className="mt-4">
          {dateError ? (
            <div
              role="alert"
              className="flex flex-col items-start gap-2 rounded-lg bg-amber-50 px-4 py-3 text-sm text-amber-800 ring-1 ring-inset ring-amber-100"
            >
              <p>{dateError} Adjust or clear the dates to load history.</p>
              <button
                type="button"
                onClick={resetDates}
                className="btn-motion rounded-lg bg-white px-3 py-1.5 text-xs font-medium text-amber-800 ring-1 ring-inset ring-amber-200 hover:bg-amber-100"
              >
                Clear dates
              </button>
            </div>
          ) : loading ||
            (movementOutOfRange &&
              movementTotal > 0 &&
              movements.length === 0) ? (
            <div aria-busy="true" aria-label="Loading stock movements">
              <MovementSkeleton />
            </div>
          ) : error ? (
            <div
              role="alert"
              className="flex flex-col items-start gap-3 rounded-lg bg-rose-50 px-5 py-5 text-rose-700 ring-1 ring-inset ring-rose-100"
            >
              <p className="text-sm">{movementErrorMessage}</p>
              <button
                type="button"
                onClick={() => reload()}
                className="btn-motion rounded-lg bg-white px-3 py-1.5 text-sm font-medium text-rose-700 ring-1 ring-inset ring-rose-200 hover:bg-rose-100"
              >
                Try again
              </button>
            </div>
          ) : movementTotal === 0 || movements.length === 0 ? (
            <div className="flex flex-col items-center justify-center gap-2 py-14 text-center">
              <span className="grid size-11 place-items-center rounded-full bg-slate-100 text-slate-500">
                {hasFilters ? (
                  <Search className="size-5" aria-hidden="true" />
                ) : (
                  <ArrowLeftRight className="size-5" aria-hidden="true" />
                )}
              </span>
              <p className="mt-1 text-sm font-medium text-navy-950">
                {hasFilters
                  ? 'No stock movements match these filters'
                  : 'No stock movements yet'}
              </p>
              <p className="max-w-sm text-sm leading-relaxed text-slate-500">
                {hasFilters
                  ? 'Try a different product, type or date range, or clear the filters to see all movements.'
                  : isAdmin
                    ? 'Record stock in or stock out to create the first movement.'
                    : 'Stock movements recorded by an administrator will appear here.'}
              </p>
              {hasFilters && (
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
              <div className={movementHeaderGrid} aria-hidden="true">
                <span>Product</span>
                <span>Type</span>
                <span className="text-right">Quantity</span>
                <span>Reference</span>
                <span>Notes</span>
                <span>Recorded by</span>
                <span>Recorded at</span>
              </div>

              <ul className="divide-y divide-slate-200/70">
                {movements.map((movement, index) => {
                  const notes = movement.notes ?? movement.note ?? null
                  const reference = movement.reference_number || null
                  const recordedBy =
                    movement.created_by_user?.full_name || 'Unknown user'
                  const recordedByTitle = recordedBy
                  return (
                    <li
                      key={movement.id}
                      className={`table-row-enter ${movementRowGrid}`}
                      style={{ '--row-index': index }}
                    >
                      {/* Product and mobile details */}
                      <div className="min-w-0">
                        <div className="flex items-start justify-between gap-4 xl:block">
                          <div className="min-w-0">
                            <p className="break-words text-sm font-semibold tracking-tight text-navy-950">
                              {movement.product?.name ||
                                `Product #${movement.product_id}`}
                            </p>
                            <p className="mt-0.5 text-xs font-medium uppercase tracking-wide text-slate-400">
                              {movement.product?.sku || 'No SKU'}
                            </p>
                          </div>
                          <div className="flex shrink-0 items-center gap-2 xl:hidden">
                            <MovementTypeBadge type={movement.movement_type} />
                            <QuantityValue
                              movement={movement}
                              className="text-sm"
                            />
                          </div>
                        </div>
                        <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2.5 text-xs sm:grid-cols-4 xl:hidden">
                          <div className="min-w-0">
                            <dt className="text-slate-400">Reference</dt>
                            <dd className="mt-0.5 break-words text-slate-700">
                              {reference || (
                                <span className="text-slate-400">
                                  No reference
                                </span>
                              )}
                            </dd>
                          </div>
                          <div className="min-w-0">
                            <dt className="text-slate-400">Notes</dt>
                            <dd
                              className="mt-0.5 line-clamp-3 break-words text-slate-700"
                              title={notes || undefined}
                            >
                              {notes || (
                                <span className="text-slate-400">No notes</span>
                              )}
                            </dd>
                          </div>
                          <div className="min-w-0">
                            <dt className="text-slate-400">Recorded by</dt>
                            <dd
                              className="mt-0.5 break-words text-slate-700"
                              title={recordedByTitle}
                            >
                              {recordedBy}
                            </dd>
                          </div>
                          <div className="min-w-0">
                            <dt className="text-slate-400">Recorded at</dt>
                            <dd className="mt-0.5 text-slate-700">
                              {formatDateTime(movement.created_at)}
                            </dd>
                          </div>
                        </dl>
                      </div>

                      {/* Desktop columns */}
                      <div className="hidden xl:block">
                        <MovementTypeBadge type={movement.movement_type} />
                      </div>
                      <QuantityValue
                        movement={movement}
                        className="hidden text-right text-sm xl:block"
                      />
                      <p
                        className="hidden truncate text-sm text-slate-600 xl:block"
                        title={reference || undefined}
                      >
                        {reference || (
                          <span className="text-slate-400">No reference</span>
                        )}
                      </p>
                      <p
                        className="hidden truncate text-sm text-slate-600 xl:block"
                        title={notes || undefined}
                      >
                        {notes || (
                          <span className="text-slate-400">No notes</span>
                        )}
                      </p>
                      <p
                        className="hidden truncate text-sm text-slate-600 xl:block"
                        title={recordedByTitle}
                      >
                        {recordedBy}
                      </p>
                      <p className="hidden text-xs leading-relaxed tabular-nums text-slate-500 xl:block">
                        {formatDateTime(movement.created_at)}
                      </p>
                    </li>
                  )
                })}
              </ul>

              <div className="flex flex-col gap-3 border-t border-slate-200 pt-4 sm:flex-row sm:items-center sm:justify-between">
                <p className="text-xs text-slate-500">
                  Showing{' '}
                  <span className="font-medium tabular-nums text-slate-700">
                    {formatNumber(movementStart)}–{formatNumber(movementEnd)}
                  </span>{' '}
                  of{' '}
                  <span className="font-medium tabular-nums text-slate-700">
                    {formatNumber(movementTotal)}
                  </span>{' '}
                  {movementTotal === 1 ? 'movement' : 'movements'}
                </p>
                {movementPages > 1 && (
                  <div className="flex items-center gap-1 self-start sm:self-auto">
                    <button
                      type="button"
                      onClick={() =>
                        setPage((current) =>
                          Math.max(1, Math.min(movementLastPage, current - 1)),
                        )
                      }
                      disabled={page <= 1}
                      className={pagerButton}
                      aria-label="Previous movements page"
                    >
                      <ChevronLeft className="size-4" aria-hidden="true" />
                      Previous
                    </button>
                    <span className="px-2 text-xs tabular-nums text-slate-500">
                      Page {formatNumber(data.page)} of{' '}
                      {formatNumber(Math.max(1, movementPages))}
                    </span>
                    <button
                      type="button"
                      onClick={() =>
                        setPage((current) =>
                          Math.min(movementPages, current + 1),
                        )
                      }
                      disabled={page >= movementPages}
                      className={pagerButton}
                      aria-label="Next movements page"
                    >
                      Next
                      <ChevronRight className="size-4" aria-hidden="true" />
                    </button>
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      </section>

      {isAdmin && stockDialog && (
        <StockChangeModal
          key={stockDialog}
          mode={stockDialog}
          onClose={() => setStockDialog(null)}
          onRecorded={handleRecorded}
        />
      )}
    </div>
  )
}
