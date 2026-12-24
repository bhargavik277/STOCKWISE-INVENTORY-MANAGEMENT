import { lazy, Suspense, useState } from 'react'
import { useAuth } from '../auth/useAuth.js'
import {
  getDashboardCategoryDistribution,
  getDashboardLowStock,
  getDashboardOverview,
  getDashboardRecentActivity,
  getDashboardStockMovements,
} from '../lib/api.js'
import {
  formatCurrencyINR,
  formatDateTime,
  formatNumber,
} from '../lib/format.js'
import { Skeleton } from '../components/ui/Skeleton.jsx'
import DateRangeFilter from '../components/ui/DateRangeFilter.jsx'
import { useApiResource } from '../hooks/useApiResource.js'
import { useCountUp } from '../hooks/useCountUp.js'
import { RefreshCw } from 'lucide-react'

// Chart code is split into its own chunks and loaded on demand.
const StockMovementChart = lazy(
  () => import('../components/charts/StockMovementChart.jsx'),
)
const CategoryDistributionChart = lazy(
  () => import('../components/charts/CategoryDistributionChart.jsx'),
)

const LOW_STOCK_PAGE_SIZE = 10
const RECENT_ACTIVITY_LIMIT = 10

const chartSkeleton = (
  <Skeleton className="h-80 w-full rounded-xl bg-slate-100 sm:h-96" aria-hidden="true" />
)

const refreshButton =
  'btn-motion inline-flex shrink-0 items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium text-slate-500 hover:bg-slate-100 hover:text-navy-950 disabled:cursor-not-allowed disabled:opacity-50'

const pagerButton =
  'btn-motion inline-flex items-center rounded-lg px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-100 hover:text-navy-950 disabled:cursor-not-allowed disabled:opacity-40'

// ---- Primary metric with count-up from the real API value ----
function PrimaryMetric({ label, value, formatter, detail, prominent, index }) {
  // useCountUp shows the final value at once when reduced motion is on.
  const animatedValue = useCountUp(Number(value) || 0)

  return (
    <div
      className="stagger-item py-6 lg:px-8 lg:py-7 lg:first:pl-0 lg:last:pr-0"
      style={{ '--stagger-index': index }}
    >
      <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-slate-500">
        {label}
      </p>
      <p
        className={`mt-3 font-semibold leading-none tracking-tight text-navy-950 tabular-nums ${
          prominent ? 'text-4xl sm:text-[2.75rem]' : 'text-3xl sm:text-[2rem]'
        }`}
      >
        {formatter(animatedValue)}
      </p>
      <p className="mt-2.5 text-xs text-slate-500">{detail}</p>
    </div>
  )
}

// ---- Secondary inline metric ----
function InlineMetric({ label, value, detail, tone = 'default' }) {
  const animatedValue = useCountUp(Number(value) || 0)
  const toneClass =
    tone === 'amber'
      ? 'text-amber-700'
      : tone === 'rose'
        ? 'text-rose-700'
        : 'text-navy-950'

  return (
    <div>
      <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-500">
        {label}
      </p>
      <p
        className={`mt-1.5 text-xl font-semibold tracking-tight tabular-nums ${toneClass}`}
      >
        {formatNumber(animatedValue)}
      </p>
      <p className="mt-1 text-xs text-slate-500">{detail}</p>
    </div>
  )
}

// ---- Low-stock row ----
function LowStockRow({ item, index }) {
  return (
    <li
      className="stagger-item flex flex-col gap-1.5 py-3.5 first:pt-0 last:pb-0 sm:flex-row sm:items-center sm:gap-4"
      style={{ '--stagger-index': index }}
    >
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium text-navy-950">
          {item.name}
        </p>
        <p className="mt-0.5 truncate text-xs text-slate-500">
          {item.sku}
          {item.category_name ? ` · ${item.category_name}` : ''}
        </p>
      </div>
      <div className="flex shrink-0 items-center gap-4 text-xs tabular-nums">
        <span className="font-medium text-amber-700">
          <span className="font-normal text-slate-400">On hand </span>
          {formatNumber(item.quantity_on_hand)}
        </span>
        <span className="text-slate-600">
          <span className="font-normal text-slate-400">Reorder </span>
          {formatNumber(item.reorder_level)}
        </span>
      </div>
    </li>
  )
}

// ---- Recent activity row ----
function RecentActivityRow({ item, index }) {
  const isStockIn = item.movement_type === 'STOCK_IN'

  return (
    <li
      className="stagger-item flex flex-col gap-1.5 py-3.5 first:pt-0 last:pb-0 sm:flex-row sm:items-center sm:gap-4"
      style={{ '--stagger-index': index }}
    >
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium text-navy-950">
          {item.product_name}
        </p>
        <p className="mt-0.5 truncate text-xs text-slate-500">{item.sku}</p>
      </div>
      <span
        className={`w-fit shrink-0 text-xs font-semibold tabular-nums ${
          isStockIn ? 'text-indigo-700' : 'text-rose-600'
        }`}
      >
        {isStockIn ? '+' : '−'}
        {formatNumber(item.quantity)}{' '}
        <span className="font-normal text-slate-400">
          {isStockIn ? 'IN' : 'OUT'}
        </span>
      </span>
      <div className="text-xs text-slate-500 sm:w-44 sm:shrink-0 sm:text-right">
        <p className="truncate">{item.created_by_user?.full_name || 'Unknown user'}</p>
        <p className="truncate text-slate-400">
          {item.reference_number || 'No reference'} ·{' '}
          {formatDateTime(item.created_at)}
        </p>
      </div>
    </li>
  )
}

function DashboardSkeleton() {
  return (
    <div className="space-y-9" aria-busy="true" aria-label="Loading dashboard">
      <div>
        <Skeleton className="h-3 w-20" />
        <Skeleton className="mt-3 h-9 w-72 max-w-full" />
        <Skeleton className="mt-3 h-3.5 w-96 max-w-full" />
      </div>
      <div className="grid gap-8 border-y border-slate-200 py-8 lg:grid-cols-3">
        {[0, 1, 2].map((item) => (
          <div key={item}>
            <Skeleton className="h-3 w-24" />
            <Skeleton className="mt-4 h-10 w-40 max-w-full" />
            <Skeleton className="mt-3 h-3 w-32" />
          </div>
        ))}
      </div>
      <Skeleton className="h-96 w-full rounded-xl bg-slate-100" />
    </div>
  )
}

export default function Dashboard() {
  const { status } = useAuth()

  // ---- Overview ----
  const {
    data: overview,
    loading: overviewLoading,
    error: overviewError,
    reload: reloadOverview,
  } = useApiResource(
    (signal) => getDashboardOverview({ signal }),
    'overview',
    { enabled: status === 'authenticated' },
  )

  // ---- Stock movements with a working date-range control ----
  const [movementRange, setMovementRange] = useState({
    startDate: undefined,
    endDate: undefined,
  })
  const movementKey = `stock-movements-${movementRange.startDate || 'default'}-${movementRange.endDate || 'default'}`
  const {
    data: movements,
    loading: movementsLoading,
    error: movementsError,
    reload: reloadMovements,
  } = useApiResource(
    (signal) =>
      getDashboardStockMovements({
        startDate: movementRange.startDate,
        endDate: movementRange.endDate,
        signal,
      }),
    movementKey,
    { enabled: status === 'authenticated' },
  )

  // ---- Category distribution ----
  const {
    data: categories,
    loading: categoriesLoading,
    error: categoriesError,
    reload: reloadCategories,
  } = useApiResource(
    (signal) => getDashboardCategoryDistribution({ signal }),
    'category-distribution',
    { enabled: status === 'authenticated' },
  )

  // ---- Low-stock page ----
  const [lowStockPage, setLowStockPage] = useState(1)
  const {
    data: lowStock,
    loading: lowStockLoading,
    error: lowStockError,
    reload: reloadLowStock,
  } = useApiResource(
    async (signal) => {
      const result = await getDashboardLowStock({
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
    `low-stock-${lowStockPage}`,
    { enabled: status === 'authenticated' },
  )

  const lowStockLastPage = Math.max(1, lowStock?.pages || 0)
  const lowStockOutOfRange = Boolean(lowStock) && lowStockPage > lowStockLastPage

  // ---- Recent activity ----
  const {
    data: recent,
    loading: recentLoading,
    error: recentError,
    reload: reloadRecent,
  } = useApiResource(
    (signal) =>
      getDashboardRecentActivity({
        limit: RECENT_ACTIVITY_LIMIT,
        signal,
      }),
    'recent-activity',
    { enabled: status === 'authenticated' },
  )

  if (overviewLoading) {
    return <DashboardSkeleton />
  }

  if (overviewError) {
    return (
      <div
        role="alert"
        className="rounded-xl bg-rose-50 px-5 py-4 text-sm text-rose-700 ring-1 ring-inset ring-rose-100"
      >
        {overviewError.message || 'Could not load the dashboard overview.'}
        <button
          type="button"
          onClick={() => reloadOverview()}
          disabled={overviewLoading}
          className={refreshButton}
        >
          <RefreshCw className="size-3.5" aria-hidden="true" />
          Retry
        </button>
      </div>
    )
  }

  if (!overview) {
    return <p className="text-slate-500">Loading dashboard…</p>
  }

  return (
    <div className="space-y-9">
      {/* Page heading */}
      <header className="stagger-item">
        <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-indigo-600">
          Overview
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-navy-950 sm:text-[2.1rem]">
          Inventory overview
        </h1>
        <p className="mt-2 max-w-2xl text-[15px] leading-relaxed text-slate-500">
          Live stock health, movement trends and alerts from your inventory
          database.
        </p>
      </header>

      {/* Grouped metrics */}
      <section className="stagger-item" style={{ '--stagger-index': 1 }}>
        <div className="grid divide-y divide-slate-200 border-y border-slate-200 lg:grid-cols-[1.35fr_1fr_1fr] lg:divide-x lg:divide-y-0">
          <PrimaryMetric
            label="Inventory value"
            value={overview.total_inventory_value}
            formatter={formatCurrencyINR}
            detail="Unit price × quantity on hand"
            prominent
            index={0}
          />
          <PrimaryMetric
            label="Units in stock"
            value={overview.total_units_in_stock}
            formatter={formatNumber}
            detail="Total quantity across all products"
            index={1}
          />
          <PrimaryMetric
            label="Total products"
            value={overview.total_products}
            formatter={formatNumber}
            detail="Active catalog items"
            index={2}
          />
        </div>
        <div className="grid grid-cols-2 gap-x-6 gap-y-5 border-b border-slate-200 py-5 sm:grid-cols-4">
          <InlineMetric
            label="Categories"
            value={overview.total_categories}
            detail="Product groups"
          />
          <InlineMetric
            label="Suppliers"
            value={overview.total_suppliers}
            detail="Registered suppliers"
          />
          <InlineMetric
            label="Low stock"
            value={overview.low_stock_products}
            detail="At or below reorder level"
            tone="amber"
          />
          <InlineMetric
            label="Out of stock"
            value={overview.out_of_stock_products}
            detail="Quantity on hand is zero"
            tone="rose"
          />
        </div>
      </section>

      {/* Stock movement chart */}
      <section className="stagger-item" style={{ '--stagger-index': 2 }}>
        <div className="max-w-2xl">
          <h2 className="text-xl font-semibold tracking-tight text-navy-950">
            Stock movement trends
          </h2>
          <p className="mt-1.5 text-sm leading-relaxed text-slate-500">
            Daily STOCK_IN and STOCK_OUT quantities in UTC. Pick a date range to
            focus the chart.
          </p>
        </div>
        <div className="mt-5">
          <DateRangeFilter
            startDate={movementRange.startDate || ''}
            endDate={movementRange.endDate || ''}
            onApply={setMovementRange}
            busy={movementsLoading}
          />
        </div>
        <div className="mt-6">
          {movementsLoading ? (
            chartSkeleton
          ) : movementsError ? (
            <p className="text-sm text-rose-600">
              {movementsError.message || 'Could not load stock movements.'}
              <button
                type="button"
                onClick={() => reloadMovements()}
                disabled={movementsLoading}
                className={refreshButton}
              >
                <RefreshCw className="size-3.5" aria-hidden="true" />
                Retry
              </button>
            </p>
          ) : !movements || movements.items.length === 0 ? (
            <p className="text-sm text-slate-500">
              No stock movement data for the selected range.
            </p>
          ) : (
            <Suspense fallback={chartSkeleton}>
              <StockMovementChart data={movements.items} />
            </Suspense>
          )}
        </div>
        {!movementsLoading && !movementsError && movements && (
          <p className="mt-3 text-xs text-slate-400">
            API range: {movements.start_date} to {movements.end_date} (
            {movements.items.length} days).
          </p>
        )}
      </section>

      {/* Category distribution chart */}
      <section
        className="stagger-item border-t border-slate-200 pt-8"
        style={{ '--stagger-index': 3 }}
      >
        <div className="max-w-2xl">
          <h2 className="text-xl font-semibold tracking-tight text-navy-950">
            Category distribution
          </h2>
          <p className="mt-1.5 text-sm leading-relaxed text-slate-500">
            Inventory value by category. Uncategorized products appear as a
            separate group.
          </p>
        </div>
        <div className="mt-5">
          {categoriesLoading ? (
            chartSkeleton
          ) : categoriesError ? (
            <p className="text-sm text-rose-600">
              {categoriesError.message || 'Could not load category data.'}
              <button
                type="button"
                onClick={() => reloadCategories()}
                disabled={categoriesLoading}
                className={refreshButton}
              >
                <RefreshCw className="size-3.5" aria-hidden="true" />
                Retry
              </button>
            </p>
          ) : !categories || categories.items.length === 0 ? (
            <p className="text-sm text-slate-500">No category data.</p>
          ) : (
            <Suspense fallback={chartSkeleton}>
              <CategoryDistributionChart data={categories.items} />
            </Suspense>
          )}
        </div>
      </section>

      {/* Alerts and activity as structured sections */}
      <div className="grid gap-10 xl:grid-cols-2">
        {/* Low-stock alerts */}
        <section
          className="stagger-item border-t border-slate-200 pt-8"
          style={{ '--stagger-index': 4 }}
        >
          <div className="flex items-start justify-between gap-4">
            <div>
              <h2 className="text-xl font-semibold tracking-tight text-navy-950">
                Low-stock alerts
              </h2>
              <p className="mt-1.5 text-sm leading-relaxed text-slate-500">
                Products at or below their reorder level.
              </p>
            </div>
            <button
              type="button"
              onClick={() => reloadLowStock()}
              disabled={lowStockLoading}
              className={refreshButton}
            >
              <RefreshCw className="size-3.5" aria-hidden="true" />
              Refresh
            </button>
          </div>

          <div className="mt-5">
            {lowStockLoading ||
            (lowStockOutOfRange &&
              lowStock.total > 0 &&
              lowStock.items.length === 0) ? (
              <Skeleton className="h-32 w-full rounded-lg bg-slate-100" aria-hidden="true" />
            ) : lowStockError ? (
              <p className="text-sm text-rose-600">
                {lowStockError.message || 'Could not load low-stock products.'}
                <button
                  type="button"
                  onClick={() => reloadLowStock()}
                  disabled={lowStockLoading}
                  className={refreshButton}
                >
                  <RefreshCw className="size-3.5" aria-hidden="true" />
                  Retry
                </button>
              </p>
            ) : !lowStock || lowStock.items.length === 0 ? (
              <p className="text-sm text-slate-500">
                No low-stock products. All items are above their reorder level.
              </p>
            ) : (
              <ul className="divide-y divide-slate-200/70">
                {lowStock.items.map((item, index) => (
                  <LowStockRow key={item.id} item={item} index={index} />
                ))}
              </ul>
            )}
          </div>

          {lowStock && lowStock.pages > 1 && (
            <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-3.5">
              <button
                type="button"
                onClick={() => setLowStockPage((page) => Math.max(1, page - 1))}
                disabled={lowStockLoading || lowStockPage <= 1}
                className={pagerButton}
              >
                Previous
              </button>
              <p className="text-center text-xs tabular-nums text-slate-500">
                Page {lowStock.page} of {lowStock.pages} (
                {formatNumber(lowStock.total)} items)
              </p>
              <button
                type="button"
                onClick={() =>
                  setLowStockPage((page) => Math.min(lowStockLastPage, page + 1))
                }
                disabled={lowStockLoading || lowStockPage >= lowStockLastPage}
                className={pagerButton}
              >
                Next
              </button>
            </div>
          )}
        </section>

        {/* Recent activity */}
        <section
          className="stagger-item border-t border-slate-200 pt-8"
          style={{ '--stagger-index': 5 }}
        >
          <div className="flex items-start justify-between gap-4">
            <div>
              <h2 className="text-xl font-semibold tracking-tight text-navy-950">
                Recent activity
              </h2>
              <p className="mt-1.5 text-sm leading-relaxed text-slate-500">
                Latest stock movements recorded in the system.
              </p>
            </div>
            <button
              type="button"
              onClick={() => reloadRecent()}
              disabled={recentLoading}
              className={refreshButton}
            >
              <RefreshCw className="size-3.5" aria-hidden="true" />
              Refresh
            </button>
          </div>

          <div className="mt-5">
            {recentLoading ? (
              <Skeleton className="h-32 w-full rounded-lg bg-slate-100" aria-hidden="true" />
            ) : recentError ? (
              <p className="text-sm text-rose-600">
                {recentError.message || 'Could not load recent activity.'}
                <button
                  type="button"
                  onClick={() => reloadRecent()}
                  disabled={recentLoading}
                  className={refreshButton}
                >
                  <RefreshCw className="size-3.5" aria-hidden="true" />
                  Retry
                </button>
              </p>
            ) : !recent || recent.items.length === 0 ? (
              <p className="text-sm text-slate-500">
                No recent activity. Start recording stock movements to see them
                here.
              </p>
            ) : (
              <ul className="divide-y divide-slate-200/70">
                {recent.items.map((item, index) => (
                  <RecentActivityRow key={item.id} item={item} index={index} />
                ))}
              </ul>
            )}
          </div>
        </section>
      </div>
    </div>
  )
}
