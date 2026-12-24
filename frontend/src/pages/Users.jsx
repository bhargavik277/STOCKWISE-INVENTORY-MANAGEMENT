import {
  ChevronLeft,
  ChevronRight,
  CircleAlert,
  Ellipsis,
  Pencil,
  Search,
  ShieldCheck,
  UserCheck,
  UserPlus,
  UserX,
  Users as UsersIcon,
  X,
} from 'lucide-react'
import { useEffect, useId, useState } from 'react'
import { useAuth } from '../auth/useAuth.js'
import { Dropdown, DropdownItem } from '../components/ui/Dropdown.jsx'
import Modal from '../components/ui/Modal.jsx'
import { Skeleton } from '../components/ui/Skeleton.jsx'
import { useApiResource } from '../hooks/useApiResource.js'
import { useToast } from '../hooks/useToast.js'
import {
  createUser,
  getApiErrorMessage,
  getUsers,
  updateUser,
  updateUserRole,
  updateUserStatus,
} from '../lib/api.js'
import { formatDate, formatNumber } from '../lib/format.js'

const PAGE_SIZE = 10
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

const inputClass =
  'w-full rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm text-navy-950 shadow-sm transition placeholder:text-slate-400 focus:border-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/20'
const labelClass = 'text-sm font-medium text-slate-700'
const secondaryButton =
  'btn-motion inline-flex items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 hover:border-slate-300 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50'
const primaryButton =
  'btn-motion inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm shadow-indigo-600/20 hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50'
const dangerButton =
  'btn-motion inline-flex items-center justify-center gap-2 rounded-lg bg-rose-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm shadow-rose-600/20 hover:bg-rose-500 disabled:cursor-not-allowed disabled:opacity-50'
const pagerButton =
  'btn-motion inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-sm font-medium text-slate-600 hover:bg-slate-100 hover:text-navy-950 disabled:cursor-not-allowed disabled:opacity-40'

function initialsOf(name) {
  const parts = String(name || '')
    .trim()
    .split(/\s+/)
    .filter(Boolean)
  const letters = parts
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('')
  return letters || '?'
}

function cleanName(value) {
  return value.trim().replace(/\s+/g, ' ')
}

function validateAccount({
  fullName,
  email,
  password,
  confirmPassword,
  requirePassword = false,
}) {
  const errors = {}
  const name = cleanName(fullName)
  if (!name) {
    errors.fullName = 'Full name is required.'
  } else if (name.length > 150) {
    errors.fullName = 'Full name must be 150 characters or less.'
  }

  const mail = email.trim()
  if (!mail) {
    errors.email = 'Email is required.'
  } else if (mail.length > 254) {
    errors.email = 'Email is too long.'
  } else if (!EMAIL_PATTERN.test(mail)) {
    errors.email = 'Enter a valid email address.'
  }

  if (requirePassword) {
    if (!password) {
      errors.password = 'Password is required.'
    } else if (password.length < 8) {
      errors.password = 'Password must be at least 8 characters.'
    } else if (password.length > 128) {
      errors.password = 'Password must be 128 characters or less.'
    } else if (!/[A-Za-z]/.test(password) || !/\d/.test(password)) {
      errors.password =
        'Password must contain at least one letter and one number.'
    }
    if (confirmPassword !== password) {
      errors.confirmPassword = 'Passwords do not match.'
    }
  }

  return errors
}

function FieldError({ id, message }) {
  if (!message) return null
  return (
    <p id={id} role="alert" className="mt-1.5 text-xs text-rose-600">
      {message}
    </p>
  )
}

function FormAlert({ children }) {
  return (
    <div
      role="alert"
      className="flex items-start gap-2.5 rounded-lg bg-rose-50 px-3.5 py-3 text-sm text-rose-700 ring-1 ring-inset ring-rose-100"
    >
      <CircleAlert className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
      <div className="min-w-0">{children}</div>
    </div>
  )
}

function RoleBadge({ role }) {
  const isAdmin = role === 'ADMIN'
  return (
    <span
      className={`inline-flex items-center rounded-md px-2 py-0.5 text-[11px] font-semibold tracking-wide ring-1 ring-inset ${
        isAdmin
          ? 'bg-indigo-50 text-indigo-700 ring-indigo-100'
          : 'bg-slate-100 text-slate-600 ring-slate-200/70'
      }`}
    >
      {isAdmin ? 'ADMIN' : 'STAFF'}
    </span>
  )
}

function StatusBadge({ active }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 text-xs font-medium ${
        active ? 'text-emerald-700' : 'text-slate-500'
      }`}
    >
      <span
        className={`size-1.5 rounded-full ${
          active ? 'bg-emerald-500' : 'bg-slate-400'
        }`}
        aria-hidden="true"
      />
      {active ? 'Active' : 'Inactive'}
    </span>
  )
}

// ---- Create STAFF account ----
function CreateUserModal({ open, onClose, onCreated }) {
  const formId = useId()
  const idPrefix = useId()
  const { toast } = useToast()
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [errors, setErrors] = useState({})
  const [submitError, setSubmitError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const handleClose = () => {
    setPassword('')
    setConfirmPassword('')
    setSubmitError('')
    setErrors({})
    onClose()
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    if (submitting) return
    const nextErrors = validateAccount({
      fullName,
      email,
      password,
      confirmPassword,
      requirePassword: true,
    })
    setErrors(nextErrors)
    setSubmitError('')
    if (Object.keys(nextErrors).length > 0) return

    setSubmitting(true)
    try {
      const created = await createUser({
        full_name: cleanName(fullName),
        email: email.trim(),
        password,
      })
      setPassword('')
      setConfirmPassword('')
      onCreated(created)
    } catch (error) {
      const message = getApiErrorMessage(error, 'Could not create the user.')
      setSubmitError(message)
      toast({
        tone: 'error',
        title: 'Could not create user',
        message,
      })
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal
      open={open}
      onClose={handleClose}
      title="Create staff account"
      description="Add a new user. They can sign in as soon as the account is created."
      footer={
        <>
          <button type="button" onClick={handleClose} className={secondaryButton}>
            Cancel
          </button>
          <button
            type="submit"
            form={formId}
            disabled={submitting}
            className={primaryButton}
          >
            <UserPlus className="size-4" aria-hidden="true" />
            {submitting ? 'Creating…' : 'Create account'}
          </button>
        </>
      }
    >
      <form id={formId} onSubmit={handleSubmit} noValidate className="space-y-4">
        {submitError && <FormAlert>{submitError}</FormAlert>}

        <div>
          <label htmlFor={`${idPrefix}-name`} className={labelClass}>
            Full name
          </label>
          <input
            id={`${idPrefix}-name`}
            type="text"
            autoComplete="off"
            value={fullName}
            onChange={(event) => setFullName(event.target.value)}
            placeholder="e.g. Priya Sharma"
            maxLength={150}
            aria-invalid={Boolean(errors.fullName)}
            aria-describedby={
              errors.fullName ? `${idPrefix}-name-error` : undefined
            }
            className={`mt-1.5 ${inputClass}`}
          />
          <FieldError
            id={`${idPrefix}-name-error`}
            message={errors.fullName}
          />
        </div>

        <div>
          <label htmlFor={`${idPrefix}-email`} className={labelClass}>
            Email address
          </label>
          <input
            id={`${idPrefix}-email`}
            type="email"
            autoComplete="off"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="name@company.com"
            aria-invalid={Boolean(errors.email)}
            aria-describedby={
              errors.email ? `${idPrefix}-email-error` : undefined
            }
            className={`mt-1.5 ${inputClass}`}
          />
          <FieldError
            id={`${idPrefix}-email-error`}
            message={errors.email}
          />
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor={`${idPrefix}-password`} className={labelClass}>
              Password
            </label>
            <input
              id={`${idPrefix}-password`}
              type="password"
              autoComplete="new-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="At least 8 characters"
              aria-invalid={Boolean(errors.password)}
              aria-describedby={
                errors.password
                  ? `${idPrefix}-password-error`
                  : `${idPrefix}-password-hint`
              }
              className={`mt-1.5 ${inputClass}`}
            />
            <FieldError
              id={`${idPrefix}-password-error`}
              message={errors.password}
            />
            {!errors.password && (
              <p
                id={`${idPrefix}-password-hint`}
                className="mt-1.5 text-xs text-slate-400"
              >
                Use a letter and a number.
              </p>
            )}
          </div>
          <div>
            <label htmlFor={`${idPrefix}-confirm`} className={labelClass}>
              Confirm password
            </label>
            <input
              id={`${idPrefix}-confirm`}
              type="password"
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(event) => setConfirmPassword(event.target.value)}
              placeholder="Repeat the password"
              aria-invalid={Boolean(errors.confirmPassword)}
              aria-describedby={
                errors.confirmPassword
                  ? `${idPrefix}-confirm-error`
                  : undefined
              }
              className={`mt-1.5 ${inputClass}`}
            />
            <FieldError
              id={`${idPrefix}-confirm-error`}
              message={errors.confirmPassword}
            />
          </div>
        </div>

        <div className="flex items-start gap-2.5 rounded-lg bg-slate-50 px-3.5 py-3 text-xs leading-relaxed text-slate-600">
          <ShieldCheck
            className="mt-0.5 size-4 shrink-0 text-slate-400"
            aria-hidden="true"
          />
          <p>
            New accounts always start with the <strong>STAFF</strong> role. You
            can change the role after the account is created.
          </p>
        </div>
      </form>
    </Modal>
  )
}

// ---- Edit name and email ----
function EditUserModal({ open, user, onClose, onSaved }) {
  const formId = useId()
  const idPrefix = useId()
  const { toast } = useToast()
  const [fullName, setFullName] = useState(user?.full_name ?? '')
  const [email, setEmail] = useState(user?.email ?? '')
  const [errors, setErrors] = useState({})
  const [submitError, setSubmitError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const nameValue = cleanName(fullName)
  const emailValue = email.trim().toLowerCase()
  const changed = user
    ? nameValue !== user.full_name || emailValue !== user.email
    : false

  const handleSubmit = async (event) => {
    event.preventDefault()
    if (submitting || !user) return
    const nextErrors = validateAccount({
      fullName,
      email,
      requirePassword: false,
    })
    setErrors(nextErrors)
    setSubmitError('')
    if (Object.keys(nextErrors).length > 0) return

    const payload = {}
    if (nameValue !== user.full_name) payload.full_name = nameValue
    if (emailValue !== user.email) payload.email = emailValue
    if (Object.keys(payload).length === 0) return

    setSubmitting(true)
    try {
      const updated = await updateUser(user.id, payload)
      onSaved(updated)
    } catch (error) {
      const message = getApiErrorMessage(error, 'Could not update the user.')
      setSubmitError(message)
      toast({
        tone: 'error',
        title: 'Could not update user',
        message,
      })
    } finally {
      setSubmitting(false)
    }
  }

  if (!user) return null

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Edit user"
      description={`Update the name or email for ${user.full_name}.`}
      footer={
        <>
          <button type="button" onClick={onClose} className={secondaryButton}>
            Cancel
          </button>
          <button
            type="submit"
            form={formId}
            disabled={submitting || !changed}
            className={primaryButton}
          >
            {submitting ? 'Saving…' : 'Save changes'}
          </button>
        </>
      }
    >
      <form id={formId} onSubmit={handleSubmit} noValidate className="space-y-4">
        {submitError && <FormAlert>{submitError}</FormAlert>}

        <div>
          <label htmlFor={`${idPrefix}-name`} className={labelClass}>
            Full name
          </label>
          <input
            id={`${idPrefix}-name`}
            type="text"
            autoComplete="off"
            value={fullName}
            onChange={(event) => setFullName(event.target.value)}
            maxLength={150}
            aria-invalid={Boolean(errors.fullName)}
            aria-describedby={
              errors.fullName ? `${idPrefix}-name-error` : undefined
            }
            className={`mt-1.5 ${inputClass}`}
          />
          <FieldError
            id={`${idPrefix}-name-error`}
            message={errors.fullName}
          />
        </div>

        <div>
          <label htmlFor={`${idPrefix}-email`} className={labelClass}>
            Email address
          </label>
          <input
            id={`${idPrefix}-email`}
            type="email"
            autoComplete="off"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            aria-invalid={Boolean(errors.email)}
            aria-describedby={
              errors.email ? `${idPrefix}-email-error` : undefined
            }
            className={`mt-1.5 ${inputClass}`}
          />
          <FieldError
            id={`${idPrefix}-email-error`}
            message={errors.email}
          />
        </div>

        <p className="text-xs leading-relaxed text-slate-500">
          Role and account status are managed separately. Passwords cannot be
          changed here.
        </p>
      </form>
    </Modal>
  )
}

// ---- Change role ----
function RoleChangeModal({ open, user, onClose, onChanged }) {
  const { toast } = useToast()
  const [submitError, setSubmitError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  if (!user) return null

  const newRole = user.role === 'ADMIN' ? 'STAFF' : 'ADMIN'
  const isDemotion = user.role === 'ADMIN'

  const handleConfirm = async () => {
    if (submitting) return
    setSubmitError('')
    setSubmitting(true)
    try {
      const updated = await updateUserRole(user.id, newRole)
      onChanged(updated)
    } catch (error) {
      let message = getApiErrorMessage(error, 'Could not change the role.')
      if (error?.status === 409) {
        message = `${message} Activate or promote another administrator first, then try again.`
      }
      setSubmitError(message)
      toast({
        tone: 'error',
        title: 'Role not changed',
        message,
      })
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Change user role"
      description={`Update access for ${user.full_name}.`}
      footer={
        <>
          <button type="button" onClick={onClose} className={secondaryButton}>
            Cancel
          </button>
          <button
            type="button"
            onClick={handleConfirm}
            disabled={submitting}
            className={isDemotion ? dangerButton : primaryButton}
          >
            {submitting
              ? 'Updating…'
              : `Change to ${newRole === 'ADMIN' ? 'ADMIN' : 'STAFF'}`}
          </button>
        </>
      }
    >
      <div className="space-y-4">
        {submitError && <FormAlert>{submitError}</FormAlert>}

        <div className="flex flex-wrap items-center gap-3 rounded-lg bg-slate-50 px-3.5 py-3">
          <div className="min-w-0">
            <p className="truncate text-sm font-medium text-navy-950">
              {user.full_name}
            </p>
            <p className="truncate text-xs text-slate-500">{user.email}</p>
          </div>
          <div className="ml-auto flex items-center gap-2.5">
            <RoleBadge role={user.role} />
            <span className="text-slate-400" aria-hidden="true">
              →
            </span>
            <RoleBadge role={newRole} />
          </div>
        </div>

        <p className="text-sm leading-relaxed text-slate-600">
          {newRole === 'ADMIN'
            ? 'Administrators can manage users, categories, products, suppliers and stock. They also see the Users page.'
            : 'Staff users can view inventory, analytics and stock history. They lose access to admin tools and the Users page.'}
        </p>

        <p className="text-sm leading-relaxed text-slate-600">
          The change takes effect at once. Existing sessions use the new role
          on the next request.
        </p>

        {isDemotion && (
          <div className="flex items-start gap-2.5 rounded-lg bg-amber-50 px-3.5 py-3 text-xs leading-relaxed text-amber-800">
            <CircleAlert
              className="mt-0.5 size-4 shrink-0"
              aria-hidden="true"
            />
            <p>
              The last active administrator cannot be demoted. If this is the
              only active administrator, the server returns a conflict and the
              role stays the same.
            </p>
          </div>
        )}
      </div>
    </Modal>
  )
}

// ---- Activate or deactivate ----
function StatusChangeModal({ open, user, onClose, onChanged }) {
  const { toast } = useToast()
  const [submitError, setSubmitError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  if (!user) return null

  const deactivating = user.is_active
  const targetActive = !deactivating

  const handleConfirm = async () => {
    if (submitting) return
    setSubmitError('')
    setSubmitting(true)
    try {
      const updated = await updateUserStatus(user.id, targetActive)
      onChanged(updated)
    } catch (error) {
      let message = getApiErrorMessage(
        error,
        'Could not update the account status.',
      )
      if (error?.status === 409) {
        message = `${message} Activate or promote another administrator first, then try again.`
      }
      setSubmitError(message)
      toast({
        tone: 'error',
        title: 'Account status not changed',
        message,
      })
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={deactivating ? 'Deactivate account' : 'Activate account'}
      description={`Update sign-in access for ${user.full_name}.`}
      footer={
        <>
          <button type="button" onClick={onClose} className={secondaryButton}>
            Cancel
          </button>
          <button
            type="button"
            onClick={handleConfirm}
            disabled={submitting}
            className={deactivating ? dangerButton : primaryButton}
          >
            {submitting
              ? 'Updating…'
              : deactivating
                ? 'Deactivate account'
                : 'Activate account'}
          </button>
        </>
      }
    >
      <div className="space-y-4">
        {submitError && <FormAlert>{submitError}</FormAlert>}

        <div className="flex flex-wrap items-center gap-3 rounded-lg bg-slate-50 px-3.5 py-3">
          <div className="min-w-0">
            <p className="truncate text-sm font-medium text-navy-950">
              {user.full_name}
            </p>
            <p className="truncate text-xs text-slate-500">{user.email}</p>
          </div>
          <div className="ml-auto">
            <StatusBadge active={targetActive} />
          </div>
        </div>

        <p className="text-sm leading-relaxed text-slate-600">
          {deactivating
            ? 'The user cannot sign in while the account is inactive. Existing sessions stop working at once. You can activate the account again later.'
            : 'The user can sign in again with their existing password. Their role stays the same.'}
        </p>

        {deactivating && user.role === 'ADMIN' && (
          <div className="flex items-start gap-2.5 rounded-lg bg-amber-50 px-3.5 py-3 text-xs leading-relaxed text-amber-800">
            <CircleAlert
              className="mt-0.5 size-4 shrink-0"
              aria-hidden="true"
            />
            <p>
              The last active administrator cannot be deactivated. If this is
              the only active administrator, the server returns a conflict and
              the account stays active.
            </p>
          </div>
        )}
      </div>
    </Modal>
  )
}

function UserListSkeleton() {
  return (
    <div className="divide-y divide-slate-200/70" aria-hidden="true">
      {[0, 1, 2, 3, 4].map((row) => (
        <div key={row} className="flex items-center gap-4 py-4">
          <Skeleton className="hidden size-9 shrink-0 rounded-full sm:block" />
          <div className="flex-1 space-y-2">
            <Skeleton className="h-3.5 w-40 max-w-[50%]" />
            <Skeleton className="h-3 w-56 max-w-[75%]" />
          </div>
          <Skeleton className="hidden h-5 w-14 rounded-md sm:block" />
          <Skeleton className="hidden h-3 w-14 rounded-full md:block" />
        </div>
      ))}
    </div>
  )
}

export default function Users() {
  const { user: currentUser } = useAuth()
  const { toast } = useToast()
  const searchId = useId()
  const roleId = useId()
  const statusId = useId()

  const [searchInput, setSearchInput] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [roleFilter, setRoleFilter] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [page, setPage] = useState(1)
  const [openMenuId, setOpenMenuId] = useState(null)
  // Each dialog gets a fresh instance when it opens, so old form state clears.
  const [dialogInstance, setDialogInstance] = useState(0)

  const [createOpen, setCreateOpen] = useState(false)
  const [editOpen, setEditOpen] = useState(false)
  const [editTarget, setEditTarget] = useState(null)
  const [roleOpen, setRoleOpen] = useState(false)
  const [roleTarget, setRoleTarget] = useState(null)
  const [statusOpen, setStatusOpen] = useState(false)
  const [statusTarget, setStatusTarget] = useState(null)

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

  const isActive =
    statusFilter === '' ? undefined : statusFilter === 'active'
  const hasAppliedFilters = Boolean(debouncedSearch || roleFilter || statusFilter)
  const showClearFilters = Boolean(searchInput || roleFilter || statusFilter)

  const { data, loading, error, reload } = useApiResource(
    async (signal) => {
      const result = await getUsers({
        page,
        pageSize: PAGE_SIZE,
        search: debouncedSearch || undefined,
        role: roleFilter || undefined,
        isActive,
        signal,
      })
      const lastPage = Math.max(1, result.pages || 0)
      if (!signal?.aborted && page > lastPage) {
        setPage(lastPage)
      }
      return result
    },
    `users-${page}-${debouncedSearch}-${roleFilter}-${statusFilter}`,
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
    setRoleFilter('')
    setStatusFilter('')
    setPage(1)
    setOpenMenuId(null)
  }

  const handleCreated = (user) => {
    setCreateOpen(false)
    toast({
      tone: 'success',
      title: 'User created',
      message: `${user.full_name} can now sign in with the STAFF role.`,
    })
    refreshList()
  }

  const handleSaved = (user) => {
    setEditOpen(false)
    toast({
      tone: 'success',
      title: 'User updated',
      message: `Details for ${user.full_name} were saved.`,
    })
    refreshList()
  }

  const handleRoleChanged = (user) => {
    setRoleOpen(false)
    toast({
      tone: 'success',
      title: 'Role updated',
      message: `${user.full_name} is now ${
        user.role === 'ADMIN' ? 'an administrator' : 'a staff user'
      }.`,
    })
    refreshList()
  }

  const handleStatusChanged = (user) => {
    setStatusOpen(false)
    toast({
      tone: 'success',
      title: user.is_active ? 'Account activated' : 'Account deactivated',
      message: user.is_active
        ? `${user.full_name} can sign in again.`
        : `${user.full_name} can no longer sign in.`,
    })
    refreshList()
  }

  const errorMessage = error
    ? getApiErrorMessage(error, 'Could not load users.')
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

  return (
    <div className="space-y-8">
      <header className="stagger-item flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-indigo-600">
            Administration
          </p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight text-navy-950 sm:text-[2.1rem]">
            Users
          </h1>
          <p className="mt-2 max-w-2xl text-[15px] leading-relaxed text-slate-500">
            Create staff accounts, update user details and control roles and
            sign-in access.
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            setDialogInstance((current) => current + 1)
            setCreateOpen(true)
          }}
          className={`${primaryButton} shrink-0 self-start sm:self-auto`}
        >
          <UserPlus className="size-4" aria-hidden="true" />
          Create user
        </button>
      </header>

      {/* Search and filters */}
      <section className="stagger-item" style={{ '--stagger-index': 1 }}>
        <div className="flex flex-col gap-3 border-y border-slate-200 py-4 sm:flex-row sm:flex-wrap sm:items-center">
          <div className="relative min-w-0 flex-1 sm:min-w-60">
            <label htmlFor={searchId} className="sr-only">
              Search users by name or email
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
              placeholder="Search by name or email"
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
            <label htmlFor={roleId} className="sr-only">
              Filter by role
            </label>
            <select
              id={roleId}
              value={roleFilter}
              onChange={(event) => {
                setRoleFilter(event.target.value)
                setPage(1)
                setOpenMenuId(null)
              }}
              className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 transition focus:border-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
            >
              <option value="">All roles</option>
              <option value="ADMIN">ADMIN</option>
              <option value="STAFF">STAFF</option>
            </select>

            <label htmlFor={statusId} className="sr-only">
              Filter by account status
            </label>
            <select
              id={statusId}
              value={statusFilter}
              onChange={(event) => {
                setStatusFilter(event.target.value)
                setPage(1)
                setOpenMenuId(null)
              }}
              className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 transition focus:border-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
            >
              <option value="">All statuses</option>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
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
      </section>

      {/* User list */}
      <section className="stagger-item" style={{ '--stagger-index': 2 }}>
        {loading || (outOfRange && data.total > 0 && data.items.length === 0) ? (
          <div aria-busy="true" aria-label="Loading users">
            <UserListSkeleton />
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
              <UsersIcon className="size-5" aria-hidden="true" />
            </span>
            <p className="mt-1 text-sm font-medium text-navy-950">
              {hasAppliedFilters
                ? 'No users match these filters'
                : 'No users yet'}
            </p>
            <p className="max-w-sm text-sm leading-relaxed text-slate-500">
              {hasAppliedFilters
                ? 'Try a different search or clear the filters to see all users.'
                : 'Create the first staff account with the button above.'}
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
              className="hidden grid-cols-[minmax(0,1.25fr)_minmax(0,1.55fr)_6.5rem_7rem_8.5rem_2.5rem] gap-4 border-b border-slate-200 px-1 pb-2.5 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-400 lg:grid"
              aria-hidden="true"
            >
              <span>User</span>
              <span>Email</span>
              <span>Role</span>
              <span>Status</span>
              <span>Registered</span>
              <span />
            </div>

            <ul className="divide-y divide-slate-200/70">
              {data.items.map((user, index) => {
                const isSelf = currentUser?.id === user.id
                const menuOpen = openMenuId === user.id
                return (
                  <li
                    key={user.id}
                    className="table-row-enter grid grid-cols-[minmax(0,1fr)_auto] items-start gap-x-4 gap-y-2 py-4 lg:grid-cols-[minmax(0,1.25fr)_minmax(0,1.55fr)_6.5rem_7rem_8.5rem_2.5rem] lg:items-center lg:gap-4"
                    style={{ '--row-index': index }}
                  >
                    {/* Name and mobile details */}
                    <div className="flex min-w-0 items-center gap-3">
                      <span
                        className="hidden size-9 shrink-0 place-items-center rounded-full bg-slate-100 text-xs font-semibold text-navy-700 sm:grid"
                        aria-hidden="true"
                      >
                        {initialsOf(user.full_name)}
                      </span>
                      <div className="min-w-0">
                        <p className="flex flex-wrap items-center gap-2 text-sm font-semibold text-navy-950">
                          <span className="truncate">{user.full_name}</span>
                          {isSelf && (
                            <span className="rounded-md bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-slate-500">
                              You
                            </span>
                          )}
                        </p>
                        <p className="mt-0.5 truncate text-sm text-slate-500 lg:hidden">
                          {user.email}
                        </p>
                        <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1.5 lg:hidden">
                          <RoleBadge role={user.role} />
                          <StatusBadge active={user.is_active} />
                          <span className="text-xs text-slate-400">
                            Joined {formatDate(user.created_at)}
                          </span>
                        </div>
                      </div>
                    </div>

                    {/* Desktop columns */}
                    <p className="hidden min-w-0 truncate text-sm text-slate-600 lg:block">
                      {user.email}
                    </p>
                    <div className="hidden lg:block">
                      <RoleBadge role={user.role} />
                    </div>
                    <div className="hidden lg:block">
                      <StatusBadge active={user.is_active} />
                    </div>
                    <p className="hidden text-sm tabular-nums text-slate-500 lg:block">
                      {formatDate(user.created_at)}
                    </p>

                    {/* Row actions */}
                    <div className="col-start-2 row-start-1 justify-self-end lg:col-start-6">
                      <Dropdown
                        open={menuOpen}
                        onClose={() => setOpenMenuId(null)}
                        align="right"
                        trigger={
                          <button
                            type="button"
                            onClick={() =>
                              setOpenMenuId(menuOpen ? null : user.id)
                            }
                            aria-haspopup="menu"
                            aria-expanded={menuOpen}
                            aria-label={`Actions for ${user.full_name}`}
                            className="btn-motion grid size-9 place-items-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-navy-950"
                          >
                            <Ellipsis className="size-4" />
                          </button>
                        }
                      >
                        <DropdownItem
                          icon={Pencil}
                          onClick={() => {
                            setOpenMenuId(null)
                            setDialogInstance((current) => current + 1)
                            setEditTarget(user)
                            setEditOpen(true)
                          }}
                        >
                          Edit details
                        </DropdownItem>
                        <DropdownItem
                          icon={ShieldCheck}
                          disabled={isSelf}
                          title={
                            isSelf
                              ? 'You cannot change your own role.'
                              : undefined
                          }
                          onClick={() => {
                            if (isSelf) return
                            setOpenMenuId(null)
                            setDialogInstance((current) => current + 1)
                            setRoleTarget(user)
                            setRoleOpen(true)
                          }}
                        >
                          Change role
                        </DropdownItem>
                        <DropdownItem
                          icon={user.is_active ? UserX : UserCheck}
                          tone={
                            user.is_active && !isSelf ? 'danger' : 'default'
                          }
                          disabled={isSelf && user.is_active}
                          title={
                            isSelf && user.is_active
                              ? 'You cannot deactivate your own account.'
                              : undefined
                          }
                          onClick={() => {
                            if (isSelf && user.is_active) return
                            setOpenMenuId(null)
                            setDialogInstance((current) => current + 1)
                            setStatusTarget(user)
                            setStatusOpen(true)
                          }}
                        >
                          {user.is_active
                            ? 'Deactivate account'
                            : 'Activate account'}
                        </DropdownItem>

                        {isSelf && (
                          <p className="border-t border-slate-100 px-3 pb-1 pt-2 text-[11px] leading-relaxed text-slate-400">
                            You cannot change your own role or deactivate your
                            own account.
                          </p>
                        )}
                      </Dropdown>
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
                {data.total === 1 ? 'user' : 'users'}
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

      <CreateUserModal
        key={`create-${dialogInstance}`}
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        onCreated={handleCreated}
      />
      <EditUserModal
        key={`edit-${dialogInstance}`}
        open={editOpen}
        user={editTarget}
        onClose={() => setEditOpen(false)}
        onSaved={handleSaved}
      />
      <RoleChangeModal
        key={`role-${dialogInstance}`}
        open={roleOpen}
        user={roleTarget}
        onClose={() => setRoleOpen(false)}
        onChanged={handleRoleChanged}
      />
      <StatusChangeModal
        key={`status-${dialogInstance}`}
        open={statusOpen}
        user={statusTarget}
        onClose={() => setStatusOpen(false)}
        onChanged={handleStatusChanged}
      />
    </div>
  )
}
