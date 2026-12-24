import { CircleAlert, Plus } from 'lucide-react'
import { useId, useState } from 'react'
import { useToast } from '../../hooks/useToast.js'
import {
  createSupplier,
  getApiErrorMessage,
  updateSupplier,
} from '../../lib/api.js'
import Modal from '../ui/Modal.jsx'

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
const PHONE_PATTERN = /^[0-9+().\-\s]+$/

const inputClass =
  'w-full rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm text-navy-950 shadow-sm transition placeholder:text-slate-400 focus:border-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/20'
const labelClass = 'text-sm font-medium text-slate-700'
const secondaryButton =
  'btn-motion inline-flex items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 hover:border-slate-300 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50'
const primaryButton =
  'btn-motion inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm shadow-indigo-600/20 hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50'

function cleanName(value) {
  return String(value || '')
    .trim()
    .replace(/\s+/g, ' ')
}

function cleanOptionalText(value) {
  const cleaned = String(value || '').trim()
  return cleaned || null
}

function normalizeEmail(value) {
  const cleaned = String(value || '').trim().toLowerCase()
  return cleaned || null
}

function supplierFormValues(supplier) {
  return {
    name: supplier?.name ?? '',
    contactPerson: supplier?.contact_person ?? '',
    email: supplier?.email ?? '',
    phone: supplier?.phone ?? '',
    address: supplier?.address ?? '',
  }
}

function validateSupplier(values) {
  const errors = {}

  const name = cleanName(values.name)
  if (!name) {
    errors.name = 'Supplier name is required.'
  } else if (name.length > 150) {
    errors.name = 'Supplier name must be 150 characters or less.'
  }

  const contact = cleanOptionalText(values.contactPerson)
  if (contact && contact.length > 150) {
    errors.contactPerson = 'Contact person must be 150 characters or less.'
  }

  const rawEmail = String(values.email || '').trim()
  if (rawEmail) {
    if (rawEmail.length > 254) {
      errors.email = 'Email address is too long.'
    } else if (!EMAIL_PATTERN.test(rawEmail)) {
      errors.email = 'Enter a valid email address.'
    }
  }

  const phone = cleanOptionalText(values.phone)
  if (phone) {
    if (phone.length > 50) {
      errors.phone = 'Phone number must be 50 characters or less.'
    } else if (!PHONE_PATTERN.test(phone)) {
      errors.phone =
        'Use digits, spaces and + ( ) . - only in the phone number.'
    } else if (!/\d/.test(phone)) {
      errors.phone = 'Phone number must contain at least one digit.'
    }
  }

  const address = cleanOptionalText(values.address)
  if (address && address.length > 2000) {
    errors.address = 'Address must be 2000 characters or less.'
  }

  return errors
}

function buildPayload(values) {
  return {
    name: cleanName(values.name),
    contact_person: cleanOptionalText(values.contactPerson),
    email: normalizeEmail(values.email),
    phone: cleanOptionalText(values.phone),
    address: cleanOptionalText(values.address),
  }
}

function valuesChanged(supplier, values) {
  const original = supplierFormValues(supplier)
  return (
    cleanName(original.name) !== cleanName(values.name) ||
    cleanOptionalText(original.contactPerson) !==
      cleanOptionalText(values.contactPerson) ||
    normalizeEmail(original.email) !== normalizeEmail(values.email) ||
    cleanOptionalText(original.phone) !== cleanOptionalText(values.phone) ||
    cleanOptionalText(original.address) !== cleanOptionalText(values.address)
  )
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

// Create and edit share this form. The parent remounts it with a key per
// dialog instance so the form state always starts fresh.
export default function SupplierFormModal({
  open,
  mode = 'create',
  supplier = null,
  onClose,
  onSaved,
}) {
  const formId = useId()
  const idPrefix = useId()
  const { toast } = useToast()
  const isEdit = mode === 'edit'
  const [values, setValues] = useState(() => supplierFormValues(supplier))
  const [errors, setErrors] = useState({})
  const [submitError, setSubmitError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const setField = (field) => (event) => {
    const { value } = event.target
    setValues((current) => ({ ...current, [field]: value }))
  }

  const changed = isEdit ? valuesChanged(supplier, values) : true

  const handleSubmit = async (event) => {
    event.preventDefault()
    if (submitting) return
    const nextErrors = validateSupplier(values)
    setErrors(nextErrors)
    setSubmitError('')
    if (Object.keys(nextErrors).length > 0) return
    if (isEdit && !changed) return

    setSubmitting(true)
    try {
      const payload = buildPayload(values)
      const saved = isEdit
        ? await updateSupplier(supplier.id, payload)
        : await createSupplier(payload)
      onSaved(saved)
    } catch (error) {
      let message = getApiErrorMessage(
        error,
        isEdit
          ? 'Could not update the supplier.'
          : 'Could not create the supplier.',
      )
      if (error?.status === 409) {
        message = `${message} Choose a different name.`
      }
      setSubmitError(message)
      toast({
        tone: 'error',
        title: isEdit ? 'Supplier not updated' : 'Supplier not created',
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
      title={isEdit ? 'Edit supplier' : 'Create supplier'}
      description={
        isEdit
          ? `Update details for ${supplier?.name || 'this supplier'}.`
          : 'Add a new supplier for product sourcing and contact details.'
      }
      footer={
        <>
          <button type="button" onClick={onClose} className={secondaryButton}>
            Cancel
          </button>
          <button
            type="submit"
            form={formId}
            disabled={submitting || (isEdit && !changed)}
            className={primaryButton}
          >
            {!isEdit && <Plus className="size-4" aria-hidden="true" />}
            {submitting
              ? isEdit
                ? 'Saving…'
                : 'Creating…'
              : isEdit
                ? 'Save changes'
                : 'Create supplier'}
          </button>
        </>
      }
    >
      <form id={formId} onSubmit={handleSubmit} noValidate className="space-y-4">
        {submitError && <FormAlert>{submitError}</FormAlert>}

        <div>
          <label htmlFor={`${idPrefix}-name`} className={labelClass}>
            Supplier name
          </label>
          <input
            id={`${idPrefix}-name`}
            type="text"
            autoComplete="off"
            value={values.name}
            onChange={setField('name')}
            placeholder="e.g. Acme Supply"
            maxLength={180}
            aria-invalid={Boolean(errors.name)}
            aria-describedby={
              errors.name ? `${idPrefix}-name-error` : `${idPrefix}-name-hint`
            }
            className={`mt-1.5 ${inputClass}`}
          />
          <FieldError id={`${idPrefix}-name-error`} message={errors.name} />
          {!errors.name && (
            <p id={`${idPrefix}-name-hint`} className="mt-1.5 text-xs text-slate-400">
              Supplier names must be unique and have 150 characters or less.
              Capital letters are not checked separately.
            </p>
          )}
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor={`${idPrefix}-contact`} className={labelClass}>
              Contact person{' '}
              <span className="font-normal text-slate-400">(optional)</span>
            </label>
            <input
              id={`${idPrefix}-contact`}
              type="text"
              autoComplete="off"
              value={values.contactPerson}
              onChange={setField('contactPerson')}
              placeholder="e.g. Priya Sharma"
              maxLength={180}
              aria-invalid={Boolean(errors.contactPerson)}
              aria-describedby={
                errors.contactPerson
                  ? `${idPrefix}-contact-error`
                  : undefined
              }
              className={`mt-1.5 ${inputClass}`}
            />
            <FieldError
              id={`${idPrefix}-contact-error`}
              message={errors.contactPerson}
            />
          </div>
          <div>
            <label htmlFor={`${idPrefix}-phone`} className={labelClass}>
              Phone{' '}
              <span className="font-normal text-slate-400">(optional)</span>
            </label>
            <input
              id={`${idPrefix}-phone`}
              type="tel"
              autoComplete="off"
              value={values.phone}
              onChange={setField('phone')}
              placeholder="e.g. +91 98765 43210"
              maxLength={70}
              aria-invalid={Boolean(errors.phone)}
              aria-describedby={
                errors.phone ? `${idPrefix}-phone-error` : undefined
              }
              className={`mt-1.5 ${inputClass}`}
            />
            <FieldError
              id={`${idPrefix}-phone-error`}
              message={errors.phone}
            />
          </div>
        </div>

        <div>
          <label htmlFor={`${idPrefix}-email`} className={labelClass}>
            Email{' '}
            <span className="font-normal text-slate-400">(optional)</span>
          </label>
          <input
            id={`${idPrefix}-email`}
            type="email"
            autoComplete="off"
            value={values.email}
            onChange={setField('email')}
            placeholder="orders@supplier.com"
            maxLength={260}
            aria-invalid={Boolean(errors.email)}
            aria-describedby={
              errors.email ? `${idPrefix}-email-error` : undefined
            }
            className={`mt-1.5 ${inputClass}`}
          />
          <FieldError id={`${idPrefix}-email-error`} message={errors.email} />
        </div>

        <div>
          <label htmlFor={`${idPrefix}-address`} className={labelClass}>
            Address{' '}
            <span className="font-normal text-slate-400">(optional)</span>
          </label>
          <textarea
            id={`${idPrefix}-address`}
            rows={3}
            value={values.address}
            onChange={setField('address')}
            placeholder="Street, city and postal code"
            maxLength={2000}
            aria-invalid={Boolean(errors.address)}
            aria-describedby={
              errors.address ? `${idPrefix}-address-error` : undefined
            }
            className={`mt-1.5 resize-y ${inputClass}`}
          />
          <FieldError
            id={`${idPrefix}-address-error`}
            message={errors.address}
          />
        </div>
      </form>
    </Modal>
  )
}
