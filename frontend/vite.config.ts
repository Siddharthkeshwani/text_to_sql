import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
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
})
