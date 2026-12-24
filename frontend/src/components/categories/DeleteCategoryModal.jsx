import { CircleAlert, Info, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useToast } from '../../hooks/useToast.js'
import { deleteCategory, getApiErrorMessage } from '../../lib/api.js'
import Modal from '../ui/Modal.jsx'

const secondaryButton =
  'btn-motion inline-flex items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 hover:border-slate-300 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50'
const dangerButton =
  'btn-motion inline-flex items-center justify-center gap-2 rounded-lg bg-rose-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm shadow-rose-600/20 hover:bg-rose-500 disabled:cursor-not-allowed disabled:opacity-50'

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

export default function DeleteCategoryModal({
  open,
  category,
  onClose,
  onDeleted,
}) {
  const { toast } = useToast()
  const [submitError, setSubmitError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  if (!category) return null

  const handleConfirm = async () => {
    if (submitting) return
    setSubmitError('')
    setSubmitting(true)
    try {
      await deleteCategory(category.id)
      onDeleted(category)
    } catch (error) {
      const message = getApiErrorMessage(
        error,
        'Could not delete the category.',
      )
      setSubmitError(message)
      toast({
        tone: 'error',
        title: 'Category not deleted',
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
      title="Delete category"
      description="This action cannot be undone."
      footer={
        <>
          <button type="button" onClick={onClose} className={secondaryButton}>
            Cancel
          </button>
          <button
            type="button"
            onClick={handleConfirm}
            disabled={submitting}
            className={dangerButton}
          >
            <Trash2 className="size-4" aria-hidden="true" />
            {submitting ? 'Deleting…' : 'Delete category'}
          </button>
        </>
      }
    >
      <div className="space-y-4">
        {submitError && <FormAlert>{submitError}</FormAlert>}

        <div className="rounded-lg bg-slate-50 px-3.5 py-3">
          <p className="text-sm font-medium text-navy-950">{category.name}</p>
          {category.description && (
            <p className="mt-0.5 line-clamp-2 text-xs text-slate-500">
              {category.description}
            </p>
          )}
        </div>

        <p className="text-sm leading-relaxed text-slate-600">
          The category is removed from the list.
        </p>

        <div className="flex items-start gap-2.5 rounded-lg bg-indigo-50 px-3.5 py-3 text-xs leading-relaxed text-indigo-800">
          <Info className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          <p>
            Deleting a category does not delete its products. Products in this
            category stay in the catalog and become uncategorized.
          </p>
        </div>
      </div>
    </Modal>
  )
}
