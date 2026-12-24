import { CircleAlert, PackagePlus } from 'lucide-react'
import { useId, useState } from 'react'
import { useToast } from '../../hooks/useToast.js'
import {
  createProduct,
  getApiErrorMessage,
  updateProduct,
} from '../../lib/api.js'
import Modal from '../ui/Modal.jsx'
import {
  buildProductPayload,
  productFormValues,
  productValuesChanged,
  validateProduct,
} from './productHelpers.js'

const inputClass =
  'w-full rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm text-navy-950 shadow-sm transition placeholder:text-slate-400 focus:border-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/20'
const labelClass = 'text-sm font-medium text-slate-700'
const secondaryButton =
  'btn-motion inline-flex items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 hover:border-slate-300 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50'
const primaryButton =
  'btn-motion inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm shadow-indigo-600/20 hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50'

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
export default function ProductFormModal({
  open,
  mode = 'create',
  product = null,
  categories = [],
  suppliers = [],
  onClose,
  onSaved,
}) {
  const formId = useId()
  const idPrefix = useId()
  const { toast } = useToast()
  const isEdit = mode === 'edit'
  const [values, setValues] = useState(() => productFormValues(product))
  const [errors, setErrors] = useState({})
  const [submitError, setSubmitError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const setField = (field) => (event) => {
    const { value } = event.target
    setValues((current) => ({ ...current, [field]: value }))
  }

  const changed = isEdit ? productValuesChanged(product, values) : true

  const handleSubmit = async (event) => {
    event.preventDefault()
    if (submitting) return
    const nextErrors = validateProduct(values)
    setErrors(nextErrors)
    setSubmitError('')
    if (Object.keys(nextErrors).length > 0) return
    if (isEdit && !changed) return

    setSubmitting(true)
    try {
      const payload = buildProductPayload(values)
      const saved = isEdit
        ? await updateProduct(product.id, payload)
        : await createProduct(payload)
      onSaved(saved)
    } catch (error) {
      let message = getApiErrorMessage(
        error,
        isEdit
          ? 'Could not update the product.'
          : 'Could not create the product.',
      )
      if (error?.status === 409) {
        message = `${message} Check the SKU and try a different one.`
      }
      setSubmitError(message)
      toast({
        tone: 'error',
        title: isEdit ? 'Product not updated' : 'Product not created',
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
      title={isEdit ? 'Edit product' : 'Create product'}
      description={
        isEdit
          ? `Update details for ${product?.name || 'this product'}. Stock quantity is not changed here.`
          : 'Add a new product to the catalog. New products start with zero stock.'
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
            {!isEdit && (
              <PackagePlus className="size-4" aria-hidden="true" />
            )}
            {submitting
              ? isEdit
                ? 'Saving…'
                : 'Creating…'
              : isEdit
                ? 'Save changes'
                : 'Create product'}
          </button>
        </>
      }
    >
      <form id={formId} onSubmit={handleSubmit} noValidate className="space-y-4">
        {submitError && <FormAlert>{submitError}</FormAlert>}

        <div>
          <label htmlFor={`${idPrefix}-name`} className={labelClass}>
            Product name
          </label>
          <input
            id={`${idPrefix}-name`}
            type="text"
            autoComplete="off"
            value={values.name}
            onChange={setField('name')}
            placeholder="e.g. Wireless Mouse"
            maxLength={200}
            aria-invalid={Boolean(errors.name)}
            aria-describedby={
              errors.name ? `${idPrefix}-name-error` : undefined
            }
            className={`mt-1.5 ${inputClass}`}
          />
          <FieldError id={`${idPrefix}-name-error`} message={errors.name} />
        </div>

        <div>
          <label htmlFor={`${idPrefix}-sku`} className={labelClass}>
            SKU
          </label>
          <input
            id={`${idPrefix}-sku`}
            type="text"
            autoComplete="off"
            value={values.sku}
            onChange={setField('sku')}
            placeholder="e.g. EL-100"
            maxLength={100}
            aria-invalid={Boolean(errors.sku)}
            aria-describedby={
              errors.sku
                ? `${idPrefix}-sku-error`
                : `${idPrefix}-sku-hint`
            }
            className={`mt-1.5 ${inputClass} uppercase placeholder:normal-case`}
          />
          <FieldError id={`${idPrefix}-sku-error`} message={errors.sku} />
          {!errors.sku && (
            <p id={`${idPrefix}-sku-hint`} className="mt-1.5 text-xs text-slate-400">
              SKUs are saved in capital letters and must be unique.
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
            rows={2}
            value={values.description}
            onChange={setField('description')}
            placeholder="Short notes about this product"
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

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor={`${idPrefix}-category`} className={labelClass}>
              Category{' '}
              <span className="font-normal text-slate-400">(optional)</span>
            </label>
            <select
              id={`${idPrefix}-category`}
              value={values.categoryId}
              onChange={setField('categoryId')}
              className={`mt-1.5 ${inputClass}`}
            >
              <option value="">No category</option>
              {categories.map((category) => (
                <option key={category.id} value={String(category.id)}>
                  {category.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor={`${idPrefix}-supplier`} className={labelClass}>
              Supplier{' '}
              <span className="font-normal text-slate-400">(optional)</span>
            </label>
            <select
              id={`${idPrefix}-supplier`}
              value={values.supplierId}
              onChange={setField('supplierId')}
              className={`mt-1.5 ${inputClass}`}
            >
              <option value="">No supplier</option>
              {suppliers.map((supplier) => (
                <option key={supplier.id} value={String(supplier.id)}>
                  {supplier.name}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor={`${idPrefix}-price`} className={labelClass}>
              Unit price (INR)
            </label>
            <input
              id={`${idPrefix}-price`}
              type="text"
              inputMode="decimal"
              autoComplete="off"
              value={values.unitPrice}
              onChange={setField('unitPrice')}
              placeholder="0.00"
              aria-invalid={Boolean(errors.unitPrice)}
              aria-describedby={
                errors.unitPrice
                  ? `${idPrefix}-price-error`
                  : undefined
              }
              className={`mt-1.5 tabular-nums ${inputClass}`}
            />
            <FieldError
              id={`${idPrefix}-price-error`}
              message={errors.unitPrice}
            />
          </div>
          <div>
            <label htmlFor={`${idPrefix}-reorder`} className={labelClass}>
              Reorder level
            </label>
            <input
              id={`${idPrefix}-reorder`}
              type="text"
              inputMode="numeric"
              autoComplete="off"
              value={values.reorderLevel}
              onChange={setField('reorderLevel')}
              placeholder="0"
              aria-invalid={Boolean(errors.reorderLevel)}
              aria-describedby={
                errors.reorderLevel
                  ? `${idPrefix}-reorder-error`
                  : undefined
              }
              className={`mt-1.5 tabular-nums ${inputClass}`}
            />
            <FieldError
              id={`${idPrefix}-reorder-error`}
              message={errors.reorderLevel}
            />
          </div>
        </div>

        <div className="flex items-start gap-2.5 rounded-lg bg-slate-50 px-3.5 py-3 text-xs leading-relaxed text-slate-600">
          <CircleAlert
            className="mt-0.5 size-4 shrink-0 text-slate-400"
            aria-hidden="true"
          />
          <p>
            {isEdit ? (
              <>
                Quantity on hand is{' '}
                <strong className="font-semibold text-navy-950">
                  {product?.quantity_on_hand ?? 0}
                </strong>
                . Stock cannot be edited here. Use stock in or stock out to
                change it.
              </>
            ) : (
              'New products start with zero stock. Use stock in after creation to add quantity.'
            )}
          </p>
        </div>
      </form>
    </Modal>
  )
}
