import axios from 'axios'

// Centralized HTTP client. Keep the same relative /api base path so both
// Docker Nginx and the Vite development proxy continue to work.
const http = axios.create({
  timeout: 15000,
  headers: { Accept: 'application/json' },
})

export default http
