/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { VitePWA } from 'vite-plugin-pwa'

// https://vite.dev/config/
export default defineConfig(({ mode }) => ({
  plugins: [
    react(),
    // In the Android app the files ship inside the APK, so a service worker
    // adds nothing but a way to serve stale code after an update.
    mode !== 'capacitor' &&
    VitePWA({
      registerType: 'autoUpdate',
      manifest: {
        name: 'Climbing Training',
        short_name: 'Climbing',
        description: 'Self-coached climbing training log and plan',
        theme_color: '#1f7a5c',
        background_color: '#ffffff',
        icons: [
          { src: 'icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: 'icon-512.png', sizes: '512x512', type: 'image/png' },
          // Android crops this one to its own shape, so the art keeps clear of the edges.
          { src: 'icon-maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
      workbox: {
        // SPA routing (client-side router) + the Review page's AI
        // drafts need fresh data, not a stale cached response.
        navigateFallbackDenylist: [/^\/api\//],
      },
    }),
  ],
  test: {
    // Pinned so tests never pick up a developer's .env.local (e.g. the live API URL).
    env: {
      VITE_API_BASE_URL: 'http://localhost:8000',
      VITE_COGNITO_DOMAIN: '',
      VITE_COGNITO_CLIENT_ID: '',
    },
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test/setup.ts'],
    coverage: {
      provider: 'v8',
      // Providing `include` itself is what makes every matching file
      // count even if no test happens to import it (the old `all`
      // option was folded into this behavior).
      include: ['src/**/*.{ts,tsx}'],
      exclude: ['src/test/**', 'src/main.tsx', 'src/vite-env.d.ts'],
      thresholds: {
        lines: 85,
        statements: 85,
        functions: 85,
        branches: 75,
      },
    },
  },
}))
