import type { ButtonHTMLAttributes } from 'react'
import { Spinner } from './Spinner'

type Props = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'secondary' | 'text' | 'danger'
  busy?: boolean
}

export function Button({ variant = 'primary', busy = false, disabled, type = 'button', className = '', children, ...props }: Props) {
  return (
    <button {...props} type={type} className={'button button-' + variant + ' ' + className}
      disabled={disabled || busy} aria-busy={busy || undefined}>
      {busy && <Spinner />}{children}
    </button>
  )
}
