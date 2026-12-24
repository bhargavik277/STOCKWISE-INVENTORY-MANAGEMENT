import { CircleAlert, Plus } from 'lucide-react'
import { useId, useState } from 'react'
import { useToast } from '../../hooks/useToast.js'
import {
  createCategory,
  getApiErrorMessage,
  updateCategory,
} from '../../lib/api.js'
import Modal from '../ui/Modal.jsx'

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

function cleanDescription(value) {
  const cleaned = String(value || '').trim()
  return cleaned || null
}

function validateCategory(name, description) {
  const errors = {}
  const clean = cleanName(name)
  if (!clean) {
    errors.name = 'Category name is required.'
  } else if (clean.length > 100) {
    errors.name = 'Category name must be 100 characters or less.'
  }
  const cleanDesc = cleanDescription(description)
  if (cleanDesc && cleanDesc.length > 2000) {
    errors.description = 'Description must be 2000 characters or less.'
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

// Create and edit share this form. The parent remounts it with a key per
// dialog instance so the form state always starts fresh.
export default function CategoryFormModal({
  open,
  mode = 'create',
  category = null,
  onClose,
  onSaved,
}) {
  const formId = useId()
  const idPrefix = useId()
  const { toast } = useToast()
  const isEdit = mode === 'edit'
  const [name, setName] = useState(category?.name ?? '')
  const [description, setDescription] = useState(category?.description ?? '')
  const [errors, setErrors] = useState({})
  const [submitError, setSubmitError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const changed = isEdit
    ? category &&
      (cleanName(name) !== category.name ||
        cleanDescription(description) !== (category.description ?? null))
    : true

  const handleSubmit = async (event) => {
    event.preventDefault()
    if (submitting) return
    const nextErrors = validateCategory(name, description)
    setErrors(nextErrors)
    setSubmitError('')
    if (Object.keys(nextErrors).length > 0) return
    if (isEdit && !changed) return

    const payload = {
      name: cleanName(name),
      description: cleanDescription(description),
    }

    setSubmitting(true)
    try {
      const saved = isEdit
        ? await updateCategory(category.id, payload)
        : await createCategory(payload)
      onSaved(saved)
    } catch (error) {
      let message = getApiErrorMessage(
        error,
        isEdit
          ? 'Could not update the category.'
          : 'Could not create the category.',
      )
      if (error?.status === 409) {
        message = `${message} Choose a different name.`
      }
      setSubmitError(message)
      toast({
        tone: 'error',
        title: isEdit ? 'Category not updated' : 'Category not created',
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
      title={isEdit ? 'Edit category' : 'Create category'}
      description={
        isEdit
          ? `Update the name or description for ${category?.name || 'this category'}.`
          : 'Add a new category to group products in the catalog.'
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
                : 'Create category'}
          </button>
        </>
      }
    >
      <form id={formId} onSubmit={handleSubmit} noValidate className="space-y-4">
        {submitError && <FormAlert>{submitError}</FormAlert>}

        <div>
          <label htmlFor={`${idPrefix}-name`} className={labelClass}>
            Category name
          </label>
          <input
            id={`${idPrefix}-name`}
            type="text"
            autoComplete="off"
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="e.g. Electronics"
            maxLength={150}
            aria-invalid={Boolean(errors.name)}
            aria-describedby={
              errors.name ? `${idPrefix}-name-error` : `${idPrefix}-name-hint`
            }
            className={`mt-1.5 ${inputClass}`}
          />
          <FieldError id={`${idPrefix}-name-error`} message={errors.name} />
          {!errors.name && (
            <p id={`${idPrefix}-name-hint`} className="mt-1.5 text-xs text-slate-400">
              Category names must be unique and have 100 characters or less.
              Capital letters are not checked separately.
            </p>
          )}
        </div>

        <div>
          <label htmlFor={`${idPrefix}-description`} className={labelClass}>
            Description{' '}
            <span className="font-normal text-slate-400">(optional)</span>
          </label>
          <textarea
            id={`${idPrefix}-description`}
            rows={3}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            placeholder="Short notes about this category"
            maxLength={2000}
            aria-invalid={Boolean(errors.description)}
            aria-describedby={
              errors.description
                ? `${idPrefix}-description-error`
                : undefined
            }
            className={`mt-1.5 resize-y ${inputClass}`}
          />
          <FieldError
            id={`${idPrefix}-description-error`}
            message={errors.description}
          />
        </div>
      </form>
    </Modal>
  )
}
