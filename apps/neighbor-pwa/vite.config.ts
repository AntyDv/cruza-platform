import { VitePWA } from 'vite-plugin-pwa';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      manifest: {
        name: 'CRUZA Vecino',
        short_name: 'CRUZA',
        lang: 'es',
        display: 'standalone',
        theme_color: '#123747',
        icons: [{ src: '/cruza-logo.svg', sizes: 'any', type: 'image/svg+xml' }],
      },
      workbox: { navigateFallbackDenylist: [/^\/api\//], globPatterns: ['**/*.{css,js,html,svg,png}'] },
    }),
  ],
});
