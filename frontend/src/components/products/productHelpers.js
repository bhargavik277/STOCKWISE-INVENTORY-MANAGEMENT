// Shared product helpers that mirror the backend product rules.

export const MAX_REORDER_LEVEL = 2147483647
const PRICE_PATTERN = /^\d{1,10}(\.\d{1,2})?$/
const INTEGER_PATTERN = /^\d+$/

export function getStockStatus(product) {
  const quantity = Number(product?.quantity_on_hand) || 0
  const reorderLevel = Number(product?.reorder_level) || 0
  if (quantity <= 0) {
    return {
      key: 'out',
      label: 'Out of stock',
      dotClass: 'bg-rose-500',
      textClass: 'text-rose-700',
    }
  }
  if (quantity <= reorderLevel) {
    return {
      key: 'low',
      label: 'Low stock',
      dotClass: 'bg-amber-500',
      textClass: 'text-amber-700',
    }
  }
  return {
    key: 'ok',
    label: 'In stock',
    dotClass: 'bg-emerald-500',
    textClass: 'text-emerald-700',
  }
}

export function cleanProductName(value) {
  return String(value || '')
    .trim()
    .replace(/\s+/g, ' ')
}

export function cleanOptionalText(value) {
  const cleaned = String(value || '').trim()
  return cleaned || null
}

// Return the form values for a product, or empty defaults for a new one.
export function productFormValues(product) {
  if (!product) {
    return {
      name: '',
      sku: '',
      description: '',
      categoryId: '',
      supplierId: '',
      unitPrice: '0.00',
      reorderLevel: '0',
    }
  }
  return {
    name: product.name || '',
    sku: product.sku || '',
    description: product.description || '',
    categoryId: product.category_id ? String(product.category_id) : '',
    supplierId: product.supplier_id ? String(product.supplier_id) : '',
    unitPrice: String(product.unit_price ?? '0.00'),
    reorderLevel: String(product.reorder_level ?? 0),
  }
}

export function validateProduct(values) {
  const errors = {}

  const name = cleanProductName(values.name)
  if (!name) {
    errors.name = 'Product name is required.'
  } else if (name.length > 150) {
    errors.name = 'Product name must be 150 characters or less.'
  }

  const sku = String(values.sku || '').trim()
  if (!sku) {
    errors.sku = 'SKU is required.'
  } else if (sku.length > 64) {
    errors.sku = 'SKU must be 64 characters or less.'
  }

  const description = cleanOptionalText(values.description)
  if (description && description.length > 2000) {
    errors.description = 'Description must be 2000 characters or less.'
  }

  const price = String(values.unitPrice ?? '').trim()
  if (!price) {
    errors.unitPrice = 'Unit price is required.'
  } else if (!PRICE_PATTERN.test(price)) {
    errors.unitPrice =
      'Enter a price from 0 to 9999999999.99 with up to 2 decimal places.'
  }

  const reorder = String(values.reorderLevel ?? '').trim()
  if (!reorder) {
    errors.reorderLevel = 'Reorder level is required.'
  } else if (!INTEGER_PATTERN.test(reorder)) {
    errors.reorderLevel = 'Reorder level must be a whole number.'
  } else if (Number(reorder) > MAX_REORDER_LEVEL) {
    errors.reorderLevel = 'Reorder level is too large.'
  }

  return errors
}

// Build the exact payload accepted by the backend. quantity_on_hand is never sent.
export function buildProductPayload(values) {
  const categoryId = values.categoryId ? Number(values.categoryId) : null
  const supplierId = values.supplierId ? Number(values.supplierId) : null
  return {
    name: cleanProductName(values.name),
    sku: String(values.sku || '')
      .trim()
      .toUpperCase(),
    description: cleanOptionalText(values.description),
    category_id: Number.isInteger(categoryId) ? categoryId : null,
    supplier_id: Number.isInteger(supplierId) ? supplierId : null,
    unit_price: String(values.unitPrice ?? '').trim(),
    reorder_level: Number(String(values.reorderLevel ?? '').trim()),
  }
}

// True when the edit form differs from the saved product.
export function productValuesChanged(product, values) {
  const original = productFormValues(product)
  return (
    cleanProductName(original.name) !== cleanProductName(values.name) ||
    String(original.sku).trim().toUpperCase() !==
      String(values.sku).trim().toUpperCase() ||
    cleanOptionalText(original.description) !==
      cleanOptionalText(values.description) ||
    original.categoryId !== values.categoryId ||
    original.supplierId !== values.supplierId ||
    Number(original.unitPrice) !== Number(values.unitPrice) ||
    Number(original.reorderLevel) !== Number(values.reorderLevel)
  )
}
