import axios from 'axios'

interface ApiErrorBody {
  detail?: unknown
}

/** Return a safe, user-facing message without relying on an untyped error. */
export function getErrorMessage(error: unknown, fallback: string): string {
  if (axios.isAxiosError<ApiErrorBody>(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === 'string' && detail.trim()) return detail
  }
  return fallback
}
