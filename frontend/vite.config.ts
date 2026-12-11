import react from '@vitejs/plugin-react'
import { Buffer } from 'node:buffer'
import { defineConfig, loadEnv } from 'vite'

function isHttpsOrigin(value: string) {
  try {
    const parsed = new URL(value)
    return parsed.protocol === 'https:' && parsed.origin === value
  } catch {
    return false
  }
}

function isPublicSupabaseKey(key: string) {
  if (/^sb_publishable_[\w-]{12,}$/.test(key)) return true
  if (!/^[\w-]+\.[\w-]+\.[\w-]+$/.test(key)) return false
  try {
    const claims = JSON.parse(Buffer.from(key.split('.')[1], 'base64url').toString('utf8'))
    // This checks deployment configuration only. Supabase verifies JWT signatures.
    return claims?.role === 'anon'
  } catch {
    return false
  }
}

export default defineConfig(({ command, mode }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_')
  const url = env.VITE_SUPABASE_URL
  const key = env.VITE_SUPABASE_ANON_KEY
  const building = command === 'build'
  if ((building || url !== undefined) && (!url || !isHttpsOrigin(url))) {
    throw new Error('VITE_SUPABASE_URL must be an HTTPS origin without a trailing slash.')
  }
  if ((building || key !== undefined) && (!key || !isPublicSupabaseKey(key))) {
    throw new Error('VITE_SUPABASE_ANON_KEY must be a Supabase publishable or legacy anon key.')
  }

  return {
    plugins: [react()],
    envPrefix: [],
    define: {
      'import.meta.env.VITE_SUPABASE_URL': JSON.stringify(url) ?? 'undefined',
      'import.meta.env.VITE_SUPABASE_ANON_KEY': JSON.stringify(key) ?? 'undefined',
    },
    server: { proxy: { '/api': 'http://localhost:8000' } },
    build: {
      rolldownOptions: {
        output: {
          manualChunks(id) {
            if (id.includes('/node_modules/@supabase/')) return 'supabase'
            if (id.includes('/node_modules/@tanstack/')) return 'tanstack'
            if (/\/node_modules\/(?:react(?:-dom|-router(?:-dom)?)?|scheduler)\//.test(id)) return 'react'
          },
        },
      },
    },
  }
})
