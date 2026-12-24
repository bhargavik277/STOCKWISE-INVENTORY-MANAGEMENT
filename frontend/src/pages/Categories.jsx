import {
  Ellipsis,
  Pencil,
  Plus,
  Search,
  Tags,
  Trash2,
  X,
} from 'lucide-react'
import { useId, useMemo, useState } from 'react'
import { useAuth } from '../auth/useAuth.js'
import CategoryFormModal from '../components/categories/CategoryFormModal.jsx'
import DeleteCategoryModal from '../components/categories/DeleteCategoryModal.jsx'
import { Dropdown, DropdownItem } from '../components/ui/Dropdown.jsx'
import { Skeleton } from '../components/ui/Skeleton.jsx'
import { useApiResource } from '../hooks/useApiResource.js'
import { useToast } from '../hooks/useToast.js'
import { getApiErrorMessage, getCategories } from '../lib/api.js'
import { formatDate, formatNumber } from '../lib/format.js'

const primaryButton =
  'btn-motion inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm shadow-indigo-600/20 hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50'

const headerGrid = {
  admin:
    'lg:grid-cols-[minmax(0,1.1fr)_minmax(0,2fr)_9rem_2.5rem]',
  staff: 'lg:grid-cols-[minmax(0,1.1fr)_minmax(0,2fr)_9rem]',
}
const rowGrid = {
  admin:
    'grid-cols-[minmax(0,1fr)_auto] lg:grid-cols-[minmax(0,1.1fr)_minmax(0,2fr)_9rem_2.5rem]',
  staff:
    'grid-cols-[minmax(0,1fr)] lg:grid-cols-[minmax(0,1.1fr)_minmax(0,2fr)_9rem]',
}

function CategoryListSkeleton() {
  return (
    <div className="divide-y divide-slate-200/70" aria-hidden="true">
      {[0, 1, 2, 3, 4].map((row) => (
        <div key={row} className="flex items-start gap-4 py-5">
          <div className="flex-1 space-y-2.5">
            <Skeleton className="h-3.5 w-36 max-w-[45%]" />
            <Skeleton className="h-3 w-72 max-w-[85%]" />
          </div>
          <Skeleton className="hidden h-3 w-20 sm:block" />
        </div>
      ))}
    </div>
  )
}

export default function Categories() {
  const { isAdmin } = useAuth()
  const { toast } = useToast()
  const searchId = useId()

  const [searchInput, setSearchInput] = useState('')
  const [openMenuId, setOpenMenuId] = useState(null)
  const [dialogInstance, setDialogInstance] = useState(0)

  const [createOpen, setCreateOpen] = useState(false)
  const [editOpen, setEditOpen] = useState(false)
  const [editTarget, setEditTarget] = useState(null)
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState(null)

  const { data, loading, error, reload } = useApiResource(
    (signal) => getCategories({ signal }),
    'categories',
  )

  const categories = useMemo(() => data || [], [data])
  const query = searchInput.trim().toLowerCase()
  const hasSearch = Boolean(query)
  const filtered = useMemo(() => {
    if (!query) return categories
    return categories.filter((category) => {
      const name = String(category.name || '').toLowerCase()
      const description = String(category.description || '').toLowerCase()
      return name.includes(query) || description.includes(query)
    })
  }, [categories, query])

  const clearSearch = () => {
    setSearchInput('')
    setOpenMenuId(null)
  }

  const openCreate = () => {
    setDialogInstance((current) => current + 1)
    setCreateOpen(true)
  }

  const openEdit = (category) => {
    setOpenMenuId(null)
    setDialogInstance((current) => current + 1)
    setEditTarget(category)
    setEditOpen(true)
  }

  const openDelete = (category) => {
    setOpenMenuId(null)
    setDialogInstance((current) => current + 1)
    setDeleteTarget(category)
    setDeleteOpen(true)
  }

  const handleCreated = (category) => {
    setCreateOpen(false)
    toast({
      tone: 'success',
      title: 'Category created',
      message: `${category.name} was added.`,
    })
    reload()
  }

  const handleSaved = (category) => {
    setEditOpen(false)
    toast({
      tone: 'success',
      title: 'Category updated',
      message: `Details for ${category.name} were saved.`,
    })
    reload()
  }

  const handleDeleted = (category) => {
    setDeleteOpen(false)
    toast({
      tone: 'success',
      title: 'Category deleted',
      message: `${category.name} was deleted. Products in this category now show as uncategorized.`,
    })
    reload()
  }

  const errorMessage = error
    ? getApiErrorMessage(error, 'Could not load categories.')
    : ''

  const gridMode = isAdmin ? 'admin' : 'staff'

  return (
    <div className="space-y-8">
      <header className="stagger-item flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-indigo-600">
            Inventory
          </p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight text-navy-950 sm:text-[2.1rem]">
            Categories
          </h1>
          <p className="mt-2 max-w-2xl text-[15px] leading-relaxed text-slate-500">
            Organize products into clear groups. Deleting a category keeps its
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
            Add category
          </button>
        )}
      </header>

      {/* Search */}
      <section className="stagger-item" style={{ '--stagger-index': 1 }}>
        <div className="flex flex-col gap-3 border-y border-slate-200 py-4 sm:flex-row sm:items-center">
          <div className="relative min-w-0 flex-1 sm:max-w-md">
            <label htmlFor={searchId} className="sr-only">
              Search categories by name or description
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
              placeholder="Search by name or description"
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
            {hasSearch && !loading && !error ? (
              <>
                <span className="font-medium tabular-nums text-slate-700">
                  {formatNumber(filtered.length)}
                </span>{' '}
                of {formatNumber(categories.length)}{' '}
                {categories.length === 1 ? 'category' : 'categories'} match
              </>
            ) : (
              'Categories are listed in alphabetical order.'
            )}
          </p>
        </div>
      </section>

      {/* Category list */}
      <section className="stagger-item" style={{ '--stagger-index': 2 }}>
        {loading ? (
          <div aria-busy="true" aria-label="Loading categories">
            <CategoryListSkeleton />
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
        ) : categories.length === 0 ? (
          <div className="flex flex-col items-center justify-center gap-2 py-16 text-center">
            <span className="grid size-11 place-items-center rounded-full bg-slate-100 text-slate-500">
              <Tags className="size-5" aria-hidden="true" />
            </span>
            <p className="mt-1 text-sm font-medium text-navy-950">
              No categories yet
            </p>
            <p className="max-w-sm text-sm leading-relaxed text-slate-500">
              {isAdmin
                ? 'Create the first category with the button above.'
                : 'Categories added by an administrator will appear here.'}
            </p>
          </div>
        ) : filtered.length === 0 ? (
          <div className="flex flex-col items-center justify-center gap-2 py-16 text-center">
            <span className="grid size-11 place-items-center rounded-full bg-slate-100 text-slate-500">
              <Search className="size-5" aria-hidden="true" />
            </span>
            <p className="mt-1 text-sm font-medium text-navy-950">
              No categories match this search
            </p>
            <p className="max-w-sm text-sm leading-relaxed text-slate-500">
              Try a different name or clear the search to see all categories.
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
          <>
            <div
              className={`hidden gap-4 border-b border-slate-200 px-1 pb-2.5 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-400 lg:grid ${headerGrid[gridMode]}`}
              aria-hidden="true"
            >
              <span>Category</span>
              <span>Description</span>
              <span>Created</span>
              {isAdmin && <span />}
            </div>

            <ul className="divide-y divide-slate-200/70">
              {filtered.map((category, index) => {
                const menuOpen = openMenuId === category.id
                return (
                  <li
                    key={category.id}
                    className={`table-row-enter grid items-start gap-x-4 gap-y-2 py-4 lg:items-center lg:gap-4 ${rowGrid[gridMode]}`}
                    style={{ '--row-index': index }}
                  >
                    {/* Name and mobile details */}
                    <div className="min-w-0">
                      <p className="break-words text-sm font-semibold tracking-tight text-navy-950">
                        {category.name}
                      </p>
                      <p
                        className={`mt-1.5 text-sm leading-relaxed text-slate-500 lg:hidden ${
                          category.description ? 'line-clamp-3' : ''
                        }`}
                      >
                        {category.description || 'No description'}
                      </p>
                      <p className="mt-1.5 text-xs text-slate-400 lg:hidden">
                        Created {formatDate(category.created_at)}
                      </p>
                    </div>

                    {/* Desktop columns */}
                    <p
                      className="hidden whitespace-pre-line break-words text-sm leading-relaxed text-slate-600 lg:line-clamp-2"
                      title={category.description || undefined}
                    >
                      {category.description || (
                        <span className="text-slate-400">No description</span>
                      )}
                    </p>
                    <p className="hidden text-sm tabular-nums text-slate-500 lg:block">
                      {formatDate(category.created_at)}
                    </p>

                    {/* Row actions */}
                    {isAdmin && (
                      <div className="col-start-2 row-start-1 justify-self-end lg:col-start-4">
                        <Dropdown
                          open={menuOpen}
                          onClose={() => setOpenMenuId(null)}
                          align="right"
                          trigger={
                            <button
                              type="button"
                              onClick={() =>
                                setOpenMenuId(menuOpen ? null : category.id)
                              }
                              aria-haspopup="menu"
                              aria-expanded={menuOpen}
                              aria-label={`Actions for ${category.name}`}
                              className="btn-motion grid size-9 place-items-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-navy-950"
                            >
                              <Ellipsis className="size-4" />
                            </button>
                          }
                        >
                          <DropdownItem
                            icon={Pencil}
                            onClick={() => openEdit(category)}
                          >
                            Edit category
                          </DropdownItem>
                          <DropdownItem
                            icon={Trash2}
                            tone="danger"
                            onClick={() => openDelete(category)}
                          >
                            Delete category
                          </DropdownItem>
                        </Dropdown>
                      </div>
                    )}
                  </li>
                )
              })}
            </ul>

            <div className="flex items-center justify-between border-t border-slate-200 pt-4">
              <p className="text-xs text-slate-500">
                Showing{' '}
                <span className="font-medium tabular-nums text-slate-700">
                  {formatNumber(filtered.length)}
                </span>{' '}
                of{' '}
                <span className="font-medium tabular-nums text-slate-700">
                  {formatNumber(categories.length)}
                </span>{' '}
                {categories.length === 1 ? 'category' : 'categories'}
              </p>
              {hasSearch && (
                <button
                  type="button"
                  onClick={clearSearch}
                  className="btn-motion rounded-lg px-2.5 py-1.5 text-xs font-medium text-indigo-600 hover:bg-indigo-50 hover:text-indigo-700"
                >
                  Reset search
                </button>
              )}
            </div>
          </>
        )}
      </section>

      {isAdmin && (
        <>
          <CategoryFormModal
            key={`create-${dialogInstance}`}
            open={createOpen}
            mode="create"
            onClose={() => setCreateOpen(false)}
            onSaved={handleCreated}
          />
          <CategoryFormModal
            key={`edit-${dialogInstance}`}
            open={editOpen}
            mode="edit"
            category={editTarget}
            onClose={() => setEditOpen(false)}
            onSaved={handleSaved}
          />
          <DeleteCategoryModal
            key={`delete-${dialogInstance}`}
            open={deleteOpen}
            category={deleteTarget}
            onClose={() => setDeleteOpen(false)}
            onDeleted={handleDeleted}
          />
        </>
      )}
    </div>
  )
}
