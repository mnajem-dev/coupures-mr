import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // Port autorisé dans CORS_ALLOWED_ORIGINS : on échoue plutôt que d'en prendre un autre.
    port: 5173,
    strictPort: true,
    // Vite ne sert que web/ par défaut : on lui ouvre aussi design/ pour importer design/tokens.css.
    fs: { allow: ['.', '../design'] },
  },
})
