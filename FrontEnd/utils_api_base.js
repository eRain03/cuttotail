const envBase = import.meta.env.VITE_API_BASE

function detectProtocol() {
  if (import.meta.env.VITE_API_PROTOCOL) {
    return import.meta.env.VITE_API_PROTOCOL
  }
  if (typeof window !== 'undefined') {
    return window.location.protocol.replace(':', '') || 'http'
  }
  return 'http'
}

function detectHost() {
  if (import.meta.env.VITE_API_HOST) {
    return import.meta.env.VITE_API_HOST
  }
  if (typeof window !== 'undefined') {
    return window.location.hostname || 'localhost'
  }
  return 'localhost'
}

function detectPort() {
  return import.meta.env.VITE_API_PORT || '8000'
}

export const API_BASE = envBase || `${detectProtocol()}://${detectHost()}:${detectPort()}`
