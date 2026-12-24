import {
  ChevronLeft,
  ChevronRight,
  Ellipsis,
  Pencil,
  Plus,
  Search,
  Trash2,
  Truck,
  X,
} from 'lucide-react'
import { useEffect, useId, useState } from 'react'
import { useAuth } from '../auth/useAuth.js'
import DeleteSupplierModal from '../components/suppliers/DeleteSupplierModal.jsx'
import SupplierFormModal from '../components/suppliers/SupplierFormModal.jsx'
import { Dropdown, DropdownItem } from '../components/ui/Dropdown.jsx'
import { Skeleton } from '../components/ui/Skeleton.jsx'
import { useApiResource } from '../hooks/useApiResource.js'
import { useToast } from '../hooks/useToast.js'
import { getApiErrorMessage, getSuppliers } from '../lib/api.js'
import { formatDate, formatNumber } from '../lib/format.js'

const PAGE_SIZE = 10

const primaryButton =
  'btn-motion inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm shadow-indigo-600/20 hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50'
const pagerButton =
  'btn-motion inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-sm font-medium text-slate-600 hover:bg-slate-100 hover:text-navy-950 disabled:cursor-not-allowed disabled:opacity-40'

const headerGrid = {
  admin:
    'xl:grid-cols-[minmax(0,1.05fr)_minmax(0,0.85fr)_minmax(0,1.2fr)_8.5rem_minmax(0,1.15fr)_2.5rem]',
  staff:
    'xl:grid-cols-[minmax(0,1.05fr)_minmax(0,0.85fr)_minmax(0,1.2fr)_8.5rem_minmax(0,1.15fr)]',
}
const rowGrid = {
  admin:
    'grid-cols-[minmax(0,1fr)_auto] xl:grid-cols-[minmax(0,1.05fr)_minmax(0,0.85fr)_minmax(0,1.2fr)_8.5rem_minmax(0,1.15fr)_2.5rem]',
  staff:
    'grid-cols-[minmax(0,1fr)] xl:grid-cols-[minmax(0,1.05fr)_minmax(0,0.85fr)_minmax(0,1.2fr)_8.5rem_minmax(0,1.15fr)]',
}

function SupplierListSkeleton() {
  return (
    <div className="divide-y divide-slate-200/70" aria-hidden="true">
      {[0, 1, 2, 3, 4].map((row) => (
        <div key={row} className="flex items-start gap-4 py-5">
          <div className="flex-1 space-y-2.5">
            <Skeleton className="h-3.5 w-40 max-w-[45%]" />
            <Skeleton className="h-3 w-72 max-w-[85%]" />
            <Skeleton className="h-3 w-52 max-w-[60%] sm:hidden" />
          </div>
          <Skeleton className="hidden h-3 w-20 xl:block" />
        </div>
      ))}
    </div>
  )
}

function RowValue({ value, preLine = false }) {
  if (!value) {
    return <span className="text-slate-400">Not provided</span>
  }
  return (
    <span className={preLine ? 'whitespace-pre-line' : undefined}>{value}</span>
  )
}

export default function Suppliers() {
  const { isAdmin } = useAuth()
  const { toast } = useToast()
  const searchId = useId()

  const [searchInput, setSearchInput] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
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

  const hasAppliedFilters = Boolean(debouncedSearch)
  const showClearFilters = Boolean(searchInput || debouncedSearch)

  const { data, loading, error, reload } = useApiResource(
    async (signal) => {
      const result = await getSuppliers({
        page,
        pageSize: PAGE_SIZE,
        search: debouncedSearch || undefined,
        signal,
      })
      const lastPage = Math.max(1, result.pages || 0)
      if (!signal?.aborted && page > lastPage) {
        setPage(lastPage)
      }
      return result
    },
    `suppliers-${page}-${debouncedSearch}`,
  )

  const suppliers = data?.items || []
  const total = data?.total || 0
  const pages = data?.pages || 0
  const lastValidPage = Math.max(1, pages)
  const outOfRange = Boolean(data) && page > lastValidPage
  const currentPage = data?.page ?? page
  const pageSize = data?.page_size ?? PAGE_SIZE
  const firstItem =
    total === 0 || suppliers.length === 0
      ? 0
      : (currentPage - 1) * pageSize + 1
  const lastItem =
    total === 0 || suppliers.length === 0
      ? 0
      : Math.min(currentPage * pageSize, total)

  const refreshList = () => {
    if (hasAppliedFilters && page > 1) setPage(1)
    else reload()
  }

  const clearSearch = () => {
    setSearchInput('')
    setDebouncedSearch('')
    setPage(1)
    setOpenMenuId(null)
  }

  const goToPage = (nextPage) => {
    setOpenMenuId(null)
    setPage(nextPage)
  }

  const openCreate = () => {
    setDialogInstance((current) => current + 1)
    setCreateOpen(true)
  }

  const openEdit = (supplier) => {
    setOpenMenuId(null)
    setDialogInstance((current) => current + 1)
    setEditTarget(supplier)
    setEditOpen(true)
  }

  const openDelete = (supplier) => {
    setOpenMenuId(null)
    setDialogInstance((current) => current + 1)
    setDeleteTarget(supplier)
    setDeleteOpen(true)
  }

  const handleCreated = (supplier) => {
    setCreateOpen(false)
    toast({
      tone: 'success',
      title: 'Supplier created',
      message: `${supplier.name} was added.`,
    })
    refreshList()
  }

  const handleSaved = (supplier) => {
    setEditOpen(false)
    toast({
      tone: 'success',
      title: 'Supplier updated',
      message: `Details for ${supplier.name} were saved.`,
    })
    refreshList()
  }

  const handleDeleted = (supplier) => {
    setDeleteOpen(false)
    toast({
      tone: 'success',
      title: 'Supplier deleted',
      message: `${supplier.name} was deleted. Linked products now show no supplier.`,
    })
    if (suppliers.length === 1 && page > 1) setPage(page - 1)
    else reload()
  }

  const errorMessage = error
    ? getApiErrorMessage(error, 'Could not load suppliers.')
    : ''

  const gridMode = isAdmin ? 'admin' : 'staff'
  const detailItems = (supplier) => [
    { label: 'Contact person', value: supplier.contact_person },
    { label: 'Email', value: supplier.email },
    { label: 'Phone', value: supplier.phone },
    { label: 'Address', value: supplier.address, preLine: true },
  ]

  return (
    <div className="space-y-8">
      <header className="stagger-item flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-indigo-600">
            Procurement
          </p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight text-navy-950 sm:text-[2.1rem]">
            Suppliers
          </h1>
          <p className="mt-2 max-w-2xl text-[15px] leading-relaxed text-slate-500">
            Keep supplier contacts in one place. Deleting a supplier keeps its
            products in the catalog.
          </p>
        </div>
        {isAdmin && (
          <button
            type="button"
            onClick={openCreate}
            className={`${primaryButton} shrink-0 self-start sm:self-auto`}
          >
            <Plus className="size-4" aria-hidden="true" />
            Add supplier
          </button>
        )}
      </header>

      {/* Search */}
      <section className="stagger-item" style={{ '--stagger-index': 1 }}>
        <div className="flex flex-col gap-3 border-y border-slate-200 py-4 sm:flex-row sm:items-center">
          <div className="relative min-w-0 flex-1 sm:max-w-md">
            <label htmlFor={searchId} className="sr-only">
              Search suppliers by name
            </label>
            <Search
              className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-400"
              aria-hidden="true"
            />
            <input
              id={searchId}
              type="search"
              value={searchInput}
              onChange={(event) => {
                setSearchInput(event.target.value)
                setOpenMenuId(null)
              }}
              placeholder="Search suppliers by name"
              maxLength={150}
              className="w-full rounded-lg border border-slate-200 bg-white py-2 pl-9 pr-9 text-sm text-navy-950 transition placeholder:text-slate-400 focus:border-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
            />
            {searchInput && (
              <button
                type="button"
                onClick={clearSearch}
                className="btn-motion absolute right-2 top-1/2 grid size-7 -translate-y-1/2 place-items-center rounded-md text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                aria-label="Clear search"
              >
                <X className="size-3.5" />
              </button>
            )}
          </div>
          <p className="text-xs text-slate-500 sm:ml-auto">
            {hasAppliedFilters && !loading && !error ? (
              <>
                <span className="font-medium tabular-nums text-slate-700">
                  {formatNumber(total)}
                </span>{' '}
                {total === 1 ? 'supplier matches' : 'suppliers match'}
              </>
            ) : (
              'Suppliers are listed in alphabetical order. Search matches names.'
            )}
          </p>
        </div>
      </section>

      {/* Supplier list */}
      <section className="stagger-item" style={{ '--stagger-index': 2 }}>
        {loading || (outOfRange && total > 0 && suppliers.length === 0) ? (
          <div aria-busy="true" aria-label="Loading suppliers">
            <SupplierListSkeleton />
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
        ) : suppliers.length === 0 ? (
          hasAppliedFilters ? (
            <div className="flex flex-col items-center justify-center gap-2 py-16 text-center">
              <span className="grid size-11 place-items-center rounded-full bg-slate-100 text-slate-500">
                <Search className="size-5" aria-hidden="true" />
              </span>
              <p className="mt-1 text-sm font-medium text-navy-950">
                No suppliers match this search
              </p>
              <p className="max-w-sm text-sm leading-relaxed text-slate-500">
                Try a different supplier name or clear the search to see all
                suppliers.
              </p>
              <button
                type="button"
                onClick={clearSearch}
                className="btn-motion mt-2 rounded-lg px-3 py-2 text-sm font-medium text-indigo-600 hover:bg-indigo-50 hover:text-indigo-700"
              >
                Clear search
              </button>
            </div>
          ) : (
            <div className="flex flex-col items-center justify-center gap-2 py-16 text-center">
              <span className="grid size-11 place-items-center rounded-full bg-slate-100 text-slate-500">
                <Truck className="size-5" aria-hidden="true" />
              </span>
              <p className="mt-1 text-sm font-medium text-navy-950">
                No suppliers yet
              </p>
              <p className="max-w-sm text-sm leading-relaxed text-slate-500">
                {isAdmin
                  ? 'Add the first supplier with the button above.'
                  : 'Suppliers added by an administrator will appear here.'}
              </p>
            </div>
          )
        ) : (
          <>
            <div
              className={`hidden gap-4 border-b border-slate-200 px-1 pb-2.5 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-400 xl:grid ${headerGrid[gridMode]}`}
              aria-hidden="true"
            >
              <span>Supplier</span>
              <span>Contact person</span>
              <span>Email</span>
              <span>Phone</span>
              <span>Address</span>
              {isAdmin && <span />}
            </div>

            <ul className="divide-y divide-slate-200/70">
              {suppliers.map((supplier, index) => {
                const menuOpen = openMenuId === supplier.id
                return (
                  <li
                    key={supplier.id}
                    className={`table-row-enter grid items-start gap-x-4 gap-y-2 py-4 xl:items-center xl:gap-4 ${rowGrid[gridMode]}`}
                    style={{ '--row-index': index }}
                  >
                    {/* Name and compact details */}
                    <div className="min-w-0">
                      <p className="break-words text-sm font-semibold tracking-tight text-navy-950">
                        {supplier.name}
                      </p>
                      <p className="mt-1 text-xs text-slate-400">
                        Added {formatDate(supplier.created_at)}
                      </p>
                      <dl className="mt-2.5 grid grid-cols-1 gap-x-6 gap-y-2 sm:grid-cols-2 xl:hidden">
                        {detailItems(supplier).map((item) => (
                          <div
                            key={item.label}
                            className={item.preLine ? 'min-w-0 sm:col-span-2' : 'min-w-0'}
                          >
                            <dt className="text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-400">
                              {item.label}
                            </dt>
                            <dd className="mt-0.5 break-words text-sm leading-relaxed text-slate-600">
                              <RowValue
                                value={item.value}
                                preLine={item.preLine}
                              />
                            </dd>
                          </div>
                        ))}
                      </dl>
                    </div>

                    {/* Desktop columns */}
                    <p
                      className="hidden truncate text-sm text-slate-600 xl:block"
                      title={supplier.contact_person || undefined}
                    >
                      <RowValue value={supplier.contact_person} />
                    </p>
                    <p
                      className="hidden truncate text-sm text-slate-600 xl:block"
                      title={supplier.email || undefined}
                    >
                      <RowValue value={supplier.email} />
                    </p>
                    <p
                      className="hidden truncate text-sm tabular-nums text-slate-600 xl:block"
                      title={supplier.phone || undefined}
                    >
                      <RowValue value={supplier.phone} />
                    </p>
                    <p
                      className="hidden truncate text-sm text-slate-600 xl:block"
                      title={supplier.address || undefined}
                    >
                      <RowValue value={supplier.address} />
                    </p>

                    {/* Row actions */}
                    {isAdmin && (
                      <div className="col-start-2 row-start-1 justify-self-end xl:col-start-6">
                        <Dropdown
                          open={menuOpen}
                          onClose={() => setOpenMenuId(null)}
                          align="right"
                          trigger={
                            <button
                              type="button"
                              onClick={() =>
                                setOpenMenuId(menuOpen ? null : supplier.id)
                              }
                              aria-haspopup="menu"
                              aria-expanded={menuOpen}
                              aria-label={`Actions for ${supplier.name}`}
                              className="btn-motion grid size-9 place-items-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-navy-950"
                            >
                              <Ellipsis className="size-4" />
                            </button>
                          }
                        >
                          <DropdownItem
                            icon={Pencil}
                            onClick={() => openEdit(supplier)}
                          >
                            Edit supplier
                          </DropdownItem>
                          <DropdownItem
                            icon={Trash2}
                            tone="danger"
                            onClick={() => openDelete(supplier)}
                          >
                            Delete supplier
                          </DropdownItem>
                        </Dropdown>
                      </div>
                    )}
                  </li>
                )
              })}
            </ul>

            <div className="flex flex-col gap-3 border-t border-slate-200 pt-4 sm:flex-row sm:items-center sm:justify-between">
              <p className="text-xs text-slate-500">
                Showing{' '}
                <span className="font-medium tabular-nums text-slate-700">
                  {formatNumber(firstItem)}–{formatNumber(lastItem)}
                </span>{' '}
                of{' '}
                <span className="font-medium tabular-nums text-slate-700">
                  {formatNumber(total)}
                </span>{' '}
                {total === 1 ? 'supplier' : 'suppliers'}
                {showClearFilters && (
                  <button
                    type="button"
                    onClick={clearSearch}
                    className="btn-motion ml-3 rounded-lg px-2 py-1 text-xs font-medium text-indigo-600 hover:bg-indigo-50 hover:text-indigo-700"
                  >
                    Reset search
                  </button>
                )}
              </p>
              {pages > 1 && (
                <div className="flex items-center gap-1 self-start sm:self-auto">
                  <button
                    type="button"
                    onClick={() =>
                      goToPage(Math.max(1, Math.min(lastValidPage, page - 1)))
                    }
                    disabled={page <= 1}
                    className={pagerButton}
                    aria-label="Previous page"
                  >
                    <ChevronLeft className="size-4" aria-hidden="true" />
                    Previous
                  </button>
                  <span className="px-2 text-xs tabular-nums text-slate-500">
                    Page {formatNumber(currentPage)} of {formatNumber(pages)}
                  </span>
                  <button
                    type="button"
                    onClick={() =>
                      goToPage(Math.min(lastValidPage, page + 1))
                    }
                    disabled={page >= pages}
                    className={pagerButton}
                    aria-label="Next page"
                  >
                    Next
                    <ChevronRight className="size-4" aria-hidden="true" />
                  </button>
                </div>
              )}
            </div>
          </>
        )}
      </section>

      {isAdmin && (
        <>
          <SupplierFormModal
            key={`create-${dialogInstance}`}
            open={createOpen}
            mode="create"
            onClose={() => setCreateOpen(false)}
            onSaved={handleCreated}
          />
          <SupplierFormModal
            key={`edit-${dialogInstance}`}
            open={editOpen}
            mode="edit"
            supplier={editTarget}
            onClose={() => setEditOpen(false)}
            onSaved={handleSaved}
          />
          <DeleteSupplierModal
            key={`delete-${dialogInstance}`}
            open={deleteOpen}
            supplier={deleteTarget}
            onClose={() => setDeleteOpen(false)}
            onDeleted={handleDeleted}
          />
        </>
      )}
    </div>
  )
}
