import { CircleAlert, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useToast } from '../../hooks/useToast.js'
import { deleteProduct, getApiErrorMessage } from '../../lib/api.js'
import { formatNumber } from '../../lib/format.js'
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

export default function DeleteProductModal({
  open,
  product,
  onClose,
  onDeleted,
}) {
  const { toast } = useToast()
  const [submitError, setSubmitError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  if (!product) return null

  const handleConfirm = async () => {
    if (submitting) return
    setSubmitError('')
    setSubmitting(true)
    try {
      await deleteProduct(product.id)
      onDeleted(product)
    } catch (error) {
      let message = getApiErrorMessage(error, 'Could not delete the product.')
      if (error?.status === 409) {
        message = `${message} Products with stock movement history stay in the system so the audit trail remains complete.`
      }
      setSubmitError(message)
      toast({
        tone: 'error',
        title: 'Product not deleted',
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
      title="Delete product"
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
            {submitting ? 'Deleting…' : 'Delete product'}
          </button>
        </>
      }
    >
      <div className="space-y-4">
        {submitError && <FormAlert>{submitError}</FormAlert>}

        <div className="rounded-lg bg-slate-50 px-3.5 py-3">
          <p className="text-sm font-medium text-navy-950">{product.name}</p>
          <p className="mt-0.5 text-xs text-slate-500">
            SKU {product.sku} · {formatNumber(product.quantity_on_hand)} in stock
          </p>
        </div>

        <p className="text-sm leading-relaxed text-slate-600">
          The product is removed from the catalog. This cannot be reversed.
        </p>

        <div className="flex items-start gap-2.5 rounded-lg bg-amber-50 px-3.5 py-3 text-xs leading-relaxed text-amber-800">
          <CircleAlert className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          <p>
            Products that already have stock movements cannot be deleted. The
            server checks this and keeps the product and its stock history.
          </p>
        </div>
      </div>
    </Modal>
  )
}
