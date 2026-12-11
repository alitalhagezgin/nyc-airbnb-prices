import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// `base` must match the GitHub repository name for GitHub Pages.
export default defineConfig({
  base: '/nyc-airbnb-prices/',
  plugins: [react()],
  build: { chunkSizeWarningLimit: 2000 }, // maplibre-gl alone is ~1.1 MB
})
