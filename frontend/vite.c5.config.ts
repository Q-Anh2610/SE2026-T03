import { execFileSync } from 'node:child_process'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const target = new URL(process.env.C5_E2E_API_URL ?? 'http://127.0.0.1:18715')
if (target.protocol !== 'http:' || target.hostname !== '127.0.0.1' || !target.port ||
    target.username || target.password || target.pathname !== '/' || target.search || target.hash) {
  throw new Error('C5_E2E_API_URL must be the isolated loopback API origin.')
}
const backendSHA = process.env.C5_E2E_BACKEND_SHA
if (process.env.CI && !backendSHA) throw new Error('C5_E2E_BACKEND_SHA must identify the prepared backend.')
if (backendSHA && backendSHA !== execFileSync('git', ['rev-parse', 'HEAD'], { encoding: 'utf8' }).trim()) {
  throw new Error('The prepared backend and the frontend checkout must use the same commit.')
}

export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': { target: target.origin, changeOrigin: true } } },
})
