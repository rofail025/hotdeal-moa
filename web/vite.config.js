import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// base: './' keeps the built files portable (Vercel, GitHub Pages, any static host)
export default defineConfig({
  plugins: [react()],
  base: './',
  build: {
    outDir: 'dist',
    sourcemap: false,
  },
})
