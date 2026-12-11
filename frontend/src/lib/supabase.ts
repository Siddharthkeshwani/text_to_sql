import { createClient } from '@supabase/supabase-js'

const url = import.meta.env.VITE_SUPABASE_URL
const key = import.meta.env.VITE_SUPABASE_ANON_KEY

function getOrigin(value: string | undefined) {
  if (!value || /[\s'"]/.test(value)) return null
  try {
    const parsed = new URL(value)
    return parsed.protocol === 'https:' && parsed.origin === value ? parsed : null
  } catch {
    return null
  }
}

const origin = getOrigin(url)
const publicKey = key && /^(?:sb_publishable_[\w-]{12,}|[\w-]+\.[\w-]+\.[\w-]+)$/.test(key) ? key : null

export const supabaseHost = origin?.hostname ?? null
export const setupIssue = !origin ? 'VITE_SUPABASE_URL' : !publicKey ? 'VITE_SUPABASE_ANON_KEY' : null
export const supabase = origin && publicKey ? createClient(origin.origin, publicKey) : null
