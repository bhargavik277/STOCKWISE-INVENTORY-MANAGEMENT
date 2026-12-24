import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { Dropdown, DropdownItem } from '../components/ui/Dropdown.jsx'
import Modal from '../components/ui/Modal.jsx'
import ToastProvider from '../components/ui/ToastProvider.jsx'
import { useToast } from '../hooks/useToast.js'

function ModalHarness({ onCloseSpy = () => {} }) {
  const [open, setOpen] = useState(false)
  const close = () => {
    onCloseSpy()
    setOpen(false)
  }
  return (
    <div>
      <button type="button" onClick={() => setOpen(true)}>
        Open dialog
      </button>
      <Modal
        open={open}
        onClose={close}
        title="Edit item"
        description="Change the item details."
        footer={
          <>
            <button type="button" onClick={close}>
              Cancel
            </button>
            <button type="button">Save</button>
          </>
        }
      >
        <label htmlFor="modal-name">Name</label>
        <input id="modal-name" />
      </Modal>
    </div>
  )
}

describe('Modal', () => {
  it('opens on trigger and closes with the close button, then restores focus', async () => {
    const user = userEvent.setup()
    render(<ModalHarness />)

    const trigger = screen.getByRole('button', { name: 'Open dialog' })
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()

    await user.click(trigger)
    const dialog = screen.getByRole('dialog', { name: 'Edit item' })
    expect(dialog).toBeInTheDocument()
    expect(screen.getByText('Change the item details.')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Close dialog' }))
    await waitFor(() =>
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument(),
    )
    await waitFor(() => expect(trigger).toHaveFocus())
  })

  it('closes when Escape is pressed', async () => {
    const user = userEvent.setup()
    const onCloseSpy = vi.fn()
    render(<ModalHarness onCloseSpy={onCloseSpy} />)

    await user.click(screen.getByRole('button', { name: 'Open dialog' }))
    expect(screen.getByRole('dialog')).toBeInTheDocument()

    await user.keyboard('{Escape}')
    expect(onCloseSpy).toHaveBeenCalledTimes(1)
    await waitFor(() =>
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument(),
    )
  })

  it('moves focus to the close button and traps Tab and Shift+Tab inside the dialog', async () => {
    const user = userEvent.setup()
    render(<ModalHarness />)

    await user.click(screen.getByRole('button', { name: 'Open dialog' }))
    const closeButton = screen.getByRole('button', { name: 'Close dialog' })
    const nameInput = screen.getByLabelText('Name')
    const cancelButton = screen.getByRole('button', { name: 'Cancel' })
    const saveButton = screen.getByRole('button', { name: 'Save' })

    await waitFor(() => expect(closeButton).toHaveFocus())

    await user.tab()
    expect(nameInput).toHaveFocus()
    await user.tab()
    expect(cancelButton).toHaveFocus()
    await user.tab()
    expect(saveButton).toHaveFocus()

    // Tab from the last focusable element wraps to the first one.
    await user.tab()
    expect(closeButton).toHaveFocus()

    // Shift+Tab from the first focusable element wraps to the last one.
    await user.tab({ shift: true })
    expect(saveButton).toHaveFocus()
  })
})

function ToastHarness() {
  const { toast } = useToast()
  return (
    <button
      type="button"
      onClick={() =>
        toast({
          tone: 'success',
          title: 'Product saved',
          message: 'Wireless Mouse was updated.',
        })
      }
    >
      Show toast
    </button>
  )
}

function ErrorToastHarness() {
  const { toast } = useToast()
  return (
    <button
      type="button"
      onClick={() =>
        toast({
          tone: 'error',
          title: 'Product not saved',
          message: 'A product with this SKU already exists.',
        })
      }
    >
      Show error toast
    </button>
  )
}

describe('ToastProvider', () => {
  it('renders a toast and removes it when dismissed', async () => {
    const user = userEvent.setup()
    render(
      <ToastProvider>
        <ToastHarness />
      </ToastProvider>,
    )

    await user.click(screen.getByRole('button', { name: 'Show toast' }))
    expect(screen.getByRole('status')).toHaveTextContent('Product saved')
    expect(screen.getByText('Wireless Mouse was updated.')).toBeInTheDocument()

    await user.click(
      screen.getByRole('button', { name: 'Dismiss notification' }),
    )
    await waitFor(() =>
      expect(screen.queryByText('Product saved')).not.toBeInTheDocument(),
    )
  })

  it('uses the alert role for error toasts', async () => {
    const user = userEvent.setup()
    render(
      <ToastProvider>
        <ErrorToastHarness />
      </ToastProvider>,
    )

    await user.click(screen.getByRole('button', { name: 'Show error toast' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Product not saved')
  })
})

function DropdownHarness({ onItemClick = () => {}, onCloseSpy = () => {} }) {
  const [open, setOpen] = useState(false)
  return (
    <div>
      <button type="button">Outside button</button>
      <Dropdown
        open={open}
        onClose={() => {
          onCloseSpy()
          setOpen(false)
        }}
        trigger={
          <button
            type="button"
            onClick={() => setOpen((current) => !current)}
            aria-haspopup="menu"
            aria-expanded={open}
          >
            Account menu
          </button>
        }
      >
        <DropdownItem
          onClick={() => {
            onItemClick()
            setOpen(false)
          }}
        >
          View details
        </DropdownItem>
        <DropdownItem>Delete</DropdownItem>
      </Dropdown>
    </div>
  )
}

describe('Dropdown', () => {
  it('opens the menu and runs the selected item action', async () => {
    const user = userEvent.setup()
    const onItemClick = vi.fn()
    render(<DropdownHarness onItemClick={onItemClick} />)

    const trigger = screen.getByRole('button', { name: 'Account menu' })
    expect(trigger).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByRole('menu')).not.toBeInTheDocument()

    await user.click(trigger)
    expect(trigger).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByRole('menu')).toBeInTheDocument()

    await user.click(screen.getByRole('menuitem', { name: 'View details' }))
    expect(onItemClick).toHaveBeenCalledTimes(1)
    await waitFor(() =>
      expect(screen.queryByRole('menu')).not.toBeInTheDocument(),
    )
  })

  it('closes on Escape and on an outside pointer click', async () => {
    const user = userEvent.setup()
    const onCloseSpy = vi.fn()
    render(<DropdownHarness onCloseSpy={onCloseSpy} />)

    const trigger = screen.getByRole('button', { name: 'Account menu' })
    await user.click(trigger)
    expect(screen.getByRole('menu')).toBeInTheDocument()

    await user.keyboard('{Escape}')
    expect(onCloseSpy).toHaveBeenCalledTimes(1)
    await waitFor(() =>
      expect(screen.queryByRole('menu')).not.toBeInTheDocument(),
    )

    await user.click(trigger)
    expect(screen.getByRole('menu')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Outside button' }))
    await waitFor(() =>
      expect(screen.queryByRole('menu')).not.toBeInTheDocument(),
    )
  })
})
