import {
  ArrowDownToLine,
  ArrowUpFromLine,
  CircleAlert,
  LoaderCircle,
  Search,
  X,
} from 'lucide-react'
import { useEffect, useId, useRef, useState } from 'react'
import { useApiResource } from '../../hooks/useApiResource.js'
import { useToast } from '../../hooks/useToast.js'
import {
  getApiErrorMessage,
  getProducts,
  stockIn,
  stockOut,
} from '../../lib/api.js'
import { formatNumber } from '../../lib/format.js'
import Modal from '../ui/Modal.jsx'

const MAX_QUANTITY = 2147483647
const MAX_REFERENCE_LENGTH = 100
const MAX_NOTES_LENGTH = 2000
const PRODUCT_PAGE_SIZE = 100
const INTEGER_PATTERN = /^\d+$/
const NEGATIVE_INTEGER_PATTERN = /^-\d+$/

const inputClass =
  'w-full rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm text-navy-950 shadow-sm transition placeholder:text-slate-400 focus:border-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/20'
const labelClass = 'text-sm font-medium text-slate-700'
const secondaryButton =
  'btn-motion inline-flex items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 hover:border-slate-300 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50'
const stockInButton =
  'btn-motion inline-flex items-center justify-center gap-2 rounded-lg bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white shadow-sm shadow-emerald-900/15 hover:bg-emerald-600 disabled:cursor-not-allowed disabled:opacity-50'
const stockOutButton =
  'btn-motion inline-flex items-center justify-center gap-2 rounded-lg bg-rose-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm shadow-rose-600/20 hover:bg-rose-500 disabled:cursor-not-allowed disabled:opacity-50'

function cleanOptionalText(value) {
  const cleaned = String(value || '').trim()
  return cleaned || null
}

function stockOnHand(product) {
  return Math.max(0, Number(product?.quantity_on_hand) || 0)
}

function validateStock(values, mode, product) {
  const errors = {}

  if (!product) {
    errors.productId = 'Select a product.'
  }

  const rawQuantity = String(values.quantity ?? '').trim()
  if (!rawQuantity) {
    errors.quantity = 'Quantity is required.'
  } else if (NEGATIVE_INTEGER_PATTERN.test(rawQuantity)) {
    errors.quantity = 'Quantity must be greater than 0.'
  } else if (!INTEGER_PATTERN.test(rawQuantity)) {
    errors.quantity = 'Quantity must be a whole number.'
  } else {
    const quantity = Number(rawQuantity)
    if (quantity <= 0) {
      errors.quantity = 'Quantity must be greater than 0.'
    } else if (quantity > MAX_QUANTITY) {
      errors.quantity = 'Quantity must be 2,147,483,647 or less.'
    } else if (mode === 'out' && product && quantity > stockOnHand(product)) {
      errors.quantity = `Quantity is more than the available stock (${formatNumber(stockOnHand(product))} units).`
    }
  }

  const reference = String(values.referenceNumber || '').trim()
  if (reference.length > MAX_REFERENCE_LENGTH) {
    errors.referenceNumber = 'Reference number must be 100 characters or less.'
  }

  const notes = String(values.notes || '').trim()
  if (notes.length > MAX_NOTES_LENGTH) {
    errors.notes = 'Notes must be 2000 characters or less.'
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

// Stock in and stock out use the same request schema and form. The parent
// mounts this only while a dialog is open, so each open starts fresh.
export default function StockChangeModal({ mode = 'in', onClose, onRecorded }) {
  const formId = useId()
  const idPrefix = useId()
  const { toast } = useToast()
  const isStockIn = mode === 'in'

  const [productSearch, setProductSearch] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [selectedProduct, setSelectedProduct] = useState(null)
  const [values, setValues] = useState({
    quantity: '',
    referenceNumber: '',
    notes: '',
  })
  const [errors, setErrors] = useState({})
  const [submitError, setSubmitError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const submittingRef = useRef(false)

  // Wait for typing to pause before searching for products.
  useEffect(() => {
    const next = productSearch.trim()
    if (next === debouncedSearch) return undefined
    const timer = window.setTimeout(() => setDebouncedSearch(next), 300)
    return () => window.clearTimeout(timer)
  }, [productSearch, debouncedSearch])

  const {
    data: productData,
    loading: productsLoading,
    error: productsError,
    reload: reloadProducts,
  } = useApiResource(
    (signal) =>
      getProducts({
        page: 1,
        pageSize: PRODUCT_PAGE_SIZE,
        search: debouncedSearch || undefined,
        signal,
      }),
    `stock-products-${debouncedSearch}`,
  )

  const fetchedProducts = productData?.items || []
  const productTotal = productData?.total || 0
  const productOptions =
    selectedProduct &&
    !fetchedProducts.some((product) => product.id === selectedProduct.id)
      ? [selectedProduct, ...fetchedProducts]
      : fetchedProducts

  const available = stockOnHand(selectedProduct)
  const rawQuantity = String(values.quantity ?? '').trim()
  const quantityValue =
    INTEGER_PATTERN.test(rawQuantity) &&
    Number(rawQuantity) > 0 &&
    Number(rawQuantity) <= MAX_QUANTITY
      ? Number(rawQuantity)
      : null
  const afterStock =
    selectedProduct && quantityValue !== null && (isStockIn || quantityValue <= available)
      ? isStockIn
        ? available + quantityValue
        : available - quantityValue
      : null

  const setField = (field) => (event) => {
    const { value } = event.target
    setValues((current) => ({ ...current, [field]: value }))
  }

  const handleProductChange = (event) => {
    const value = event.target.value
    const product = value
      ? productOptions.find((item) => String(item.id) === value) || null
      : null
    setSelectedProduct(product)
    setErrors((current) => ({
      ...current,
      productId: undefined,
      quantity: product ? current.quantity : undefined,
    }))
  }

  const clearProductSearch = () => {
    setProductSearch('')
    setDebouncedSearch('')
  }

  const requestClose = () => {
    if (submittingRef.current) return
    onClose()
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    if (submittingRef.current) return
    const nextErrors = validateStock(values, mode, selectedProduct)
    setErrors(nextErrors)
    setSubmitError('')
    if (Object.keys(nextErrors).length > 0) return

    submittingRef.current = true
    setSubmitting(true)
    try {
      const payload = {
        product_id: selectedProduct.id,
        quantity: Number(String(values.quantity).trim()),
        reference_number: cleanOptionalText(values.referenceNumber),
        notes: cleanOptionalText(values.notes),
      }
      const movement = isStockIn
        ? await stockIn(payload)
        : await stockOut(payload)
      onRecorded(movement, mode, selectedProduct)
    } catch (error) {
      let message
      if (error?.status === 409) {
        message =
          'Insufficient stock for this product. Reduce the quantity or check the available stock.'
      } else {
        message = getApiErrorMessage(
          error,
          isStockIn
            ? 'Could not record the stock in.'
            : 'Could not record the stock out.',
        )
      }
      setSubmitError(message)
      toast({
        tone: 'error',
        title: isStockIn
          ? 'Stock in not recorded'
          : 'Stock out not recorded',
        message,
      })
    } finally {
      submittingRef.current = false
      setSubmitting(false)
    }
  }

  const DirectionIcon = isStockIn ? ArrowDownToLine : ArrowUpFromLine

  return (
    <Modal
      open
      onClose={requestClose}
      title={isStockIn ? 'Record stock in' : 'Record stock out'}
      description={
        isStockIn
          ? 'Add stock to a product. Stock increases after a successful operation.'
          : 'Remove stock from a product. Stock decreases after a successful operation.'
      }
      footer={
        <>
          <button
            type="button"
            onClick={requestClose}
            disabled={submitting}
            className={secondaryButton}
          >
            Cancel
          </button>
          <button
            type="submit"
            form={formId}
            disabled={submitting}
            className={isStockIn ? stockInButton : stockOutButton}
          >
            {submitting ? (
              <LoaderCircle
                className="size-4 animate-spin motion-reduce:animate-none"
                aria-hidden="true"
              />
            ) : (
              <DirectionIcon className="size-4" aria-hidden="true" />
            )}
            {submitting
              ? 'Recording…'
              : isStockIn
                ? 'Record stock in'
                : 'Record stock out'}
          </button>
        </>
      }
    >
      <form id={formId} onSubmit={handleSubmit} noValidate className="space-y-4">
        {submitError && <FormAlert>{submitError}</FormAlert>}

        <div>
          <label htmlFor={`${idPrefix}-product`} className={labelClass}>
            Product
          </label>
          <div className="relative mt-1.5">
            <label htmlFor={`${idPrefix}-product-search`} className="sr-only">
              Search products by name or SKU
            </label>
            <Search
              className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-400"
              aria-hidden="true"
            />
            <input
              id={`${idPrefix}-product-search`}
              type="search"
              autoComplete="off"
              value={productSearch}
              onChange={(event) => setProductSearch(event.target.value)}
              placeholder="Search products by name or SKU"
              className="w-full rounded-lg border border-slate-200 bg-white py-2 pl-9 pr-9 text-sm text-navy-950 shadow-sm transition placeholder:text-slate-400 focus:border-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
            />
            {productSearch && (
              <button
                type="button"
                onClick={clearProductSearch}
                className="btn-motion absolute right-2 top-1/2 grid size-7 -translate-y-1/2 place-items-center rounded-md text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                aria-label="Clear product search"
              >
                <X className="size-3.5" aria-hidden="true" />
              </button>
            )}
          </div>
          <select
            id={`${idPrefix}-product`}
            value={selectedProduct ? String(selectedProduct.id) : ''}
            onChange={handleProductChange}
            disabled={productsLoading && productOptions.length === 0}
            aria-invalid={Boolean(errors.productId)}
            aria-describedby={
              errors.productId ? `${idPrefix}-product-error` : undefined
            }
            className={`mt-2 ${inputClass}`}
          >
            <option value="">
              {productsLoading && productOptions.length === 0
                ? 'Loading products…'
                : productOptions.length === 0
                  ? 'No products available'
                  : 'Select a product'}
            </option>
            {productOptions.map((product) => (
              <option key={product.id} value={String(product.id)}>
                {product.name} — {product.sku} ·{' '}
                {formatNumber(stockOnHand(product))} in stock
              </option>
            ))}
          </select>
          <FieldError
            id={`${idPrefix}-product-error`}
            message={errors.productId}
          />
          {productsError && (
            <p className="mt-1.5 text-xs text-rose-600">
              Could not load products.{' '}
              <button
                type="button"
                onClick={() => reloadProducts()}
                className="btn-motion font-medium text-indigo-600 underline-offset-2 hover:underline"
              >
                Try again
              </button>
            </p>
          )}
          {!productsError &&
            !productsLoading &&
            productData &&
            productOptions.length === 0 && (
              <p className="mt-1.5 text-xs text-slate-500">
                {debouncedSearch
                  ? 'No products match this search.'
                  : 'No products exist yet. Add a product before recording stock.'}
              </p>
            )}
          {!productsError &&
            !productsLoading &&
            productData &&
            productTotal > fetchedProducts.length &&
            fetchedProducts.length > 0 && (
              <p className="mt-1.5 text-xs text-slate-400">
                Showing {formatNumber(fetchedProducts.length)} of{' '}
                {formatNumber(productTotal)} products. Search to narrow the
                list.
              </p>
            )}
        </div>

        {selectedProduct && (
          <div
            className={`rounded-lg px-3.5 py-3 text-sm ring-1 ring-inset ${
              isStockIn
                ? 'bg-emerald-50/70 ring-emerald-100'
                : 'bg-rose-50/60 ring-rose-100'
            }`}
          >
            <div className="flex items-center justify-between gap-3">
              <span className="text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-500">
                {isStockIn ? 'Current stock' : 'Available stock'}
              </span>
              <span className="text-sm font-semibold tabular-nums text-navy-950">
                {formatNumber(available)} units
              </span>
            </div>
            <div
              aria-live="polite"
              className="mt-2 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-sm text-slate-600"
            >
              {afterStock !== null ? (
                <p>
                  After this operation:{' '}
                  <span className="font-semibold tabular-nums text-navy-950">
                    {formatNumber(afterStock)} units
                  </span>
                </p>
              ) : (
                <p>
                  {isStockIn
                    ? 'Stock increases by the quantity you enter.'
                    : 'Stock decreases by the quantity you enter.'}
                </p>
              )}
              <p className="text-xs text-slate-400">SKU {selectedProduct.sku}</p>
            </div>
          </div>
        )}

        <div>
          <label htmlFor={`${idPrefix}-quantity`} className={labelClass}>
            Quantity
          </label>
          <input
            id={`${idPrefix}-quantity`}
            type="number"
            inputMode="numeric"
            min="1"
            max={MAX_QUANTITY}
            step="1"
            value={values.quantity}
            onChange={setField('quantity')}
            placeholder="e.g. 25"
            aria-invalid={Boolean(errors.quantity)}
            aria-describedby={
              errors.quantity
                ? `${idPrefix}-quantity-error`
                : `${idPrefix}-quantity-hint`
            }
            className={`mt-1.5 ${inputClass}`}
          />
          <FieldError
            id={`${idPrefix}-quantity-error`}
            message={errors.quantity}
          />
          {!errors.quantity && (
            <p
              id={`${idPrefix}-quantity-hint`}
              className="mt-1.5 text-xs text-slate-400"
            >
              Enter a whole number greater than 0.{' '}
              {isStockIn
                ? 'Stock increases by this amount.'
                : 'Stock decreases by this amount.'}
            </p>
          )}
        </div>

        <div>
          <label htmlFor={`${idPrefix}-reference`} className={labelClass}>
            Reference number{' '}
            <span className="font-normal text-slate-400">(optional)</span>
          </label>
          <input
            id={`${idPrefix}-reference`}
            type="text"
            autoComplete="off"
            value={values.referenceNumber}
            onChange={setField('referenceNumber')}
            placeholder={isStockIn ? 'e.g. PO-2026-001' : 'e.g. SO-2026-014'}
            maxLength={MAX_REFERENCE_LENGTH}
            aria-invalid={Boolean(errors.referenceNumber)}
            aria-describedby={
              errors.referenceNumber
                ? `${idPrefix}-reference-error`
                : undefined
            }
            className={`mt-1.5 ${inputClass}`}
          />
          <FieldError
            id={`${idPrefix}-reference-error`}
            message={errors.referenceNumber}
          />
        </div>

        <div>
          <label htmlFor={`${idPrefix}-notes`} className={labelClass}>
            Notes{' '}
            <span className="font-normal text-slate-400">(optional)</span>
          </label>
          <textarea
            id={`${idPrefix}-notes`}
            rows={2}
            value={values.notes}
            onChange={setField('notes')}
            placeholder={
              isStockIn
                ? 'e.g. Received from supplier against purchase order'
                : 'e.g. Issued for customer order'
            }
            maxLength={MAX_NOTES_LENGTH}
            aria-invalid={Boolean(errors.notes)}
            aria-describedby={
              errors.notes ? `${idPrefix}-notes-error` : undefined
            }
            className={`mt-1.5 resize-y ${inputClass}`}
          />
          <FieldError id={`${idPrefix}-notes-error`} message={errors.notes} />
        </div>
      </form>
    </Modal>
  )
}
