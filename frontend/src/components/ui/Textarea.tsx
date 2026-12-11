import type { ComponentProps } from 'react'
export function Textarea({ className = '', ...props }: ComponentProps<'textarea'>) {
  return <textarea {...props} className={'input textarea ' + className} />
}
