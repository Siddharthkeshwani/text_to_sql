/* eslint-disable react-refresh/only-export-components */
import { createContext, useContext, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { X } from 'lucide-react'

type Tone = 'success' | 'error'
type Message = { text: string; tone: Tone }
const ToastContext = createContext<(text: string, tone?: Tone) => void>(() => {})

export function Toaster({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<Message | null>(null)
  useEffect(() => {
    if (!toast) return
    const timer = window.setTimeout(() => setToast(null), 5000)
    return () => window.clearTimeout(timer)
  }, [toast])
  return <ToastContext.Provider value={(text, tone = 'success') => setToast({ text, tone })}>
    {children}
    {toast && <div className={'toast toast-' + toast.tone} role={toast.tone === 'error' ? 'alert' : 'status'}>
      <span>{toast.text}</span>
      <button onClick={() => setToast(null)} aria-label="Dismiss notification"><X size={16} aria-hidden /></button>
    </div>}
  </ToastContext.Provider>
}

export function useToast() {
  return useContext(ToastContext)
}
