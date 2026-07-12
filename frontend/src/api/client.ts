import axios from 'axios'

const API_BASE = '/api/v1'

export const api = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
  headers: { 'Content-Type': 'application/json' },
})

// ============================================================
// Health
// ============================================================

export const healthApi = {
  check: () => axios.get('/api/health', { timeout: 3000 }),
}

// ============================================================
// Simulation
// ============================================================

export const simulationApi = {
  getState: () => api.get('/simulation/state'),
  start: (config?: { duration_days?: number; initial_speed?: number }) =>
    api.post('/simulation/start', config || {}),
  pause: () => api.post('/simulation/pause'),
  resume: () => api.post('/simulation/resume'),
  stop: () => api.post('/simulation/stop'),
  setSpeed: (speed: number) => api.post('/simulation/speed', { speed }),
  getEvents: (params?: { page?: number; page_size?: number; since_id?: string }) =>
    api.get('/simulation/events', { params }),
}

// ============================================================
// Vessels
// ============================================================

export const vesselsApi = {
  list: () => api.get('/vessels'),
  get: (imo: string) => api.get(`/vessels/${imo}`),
}

// ============================================================
// World Mode
// ============================================================

export const worldApi = {
  getMode: () => api.get('/world/mode'),
  setMode: (mode: 'simulation' | 'live_ais') =>
    api.post('/world/mode', { mode }),
}

// ============================================================
// Ports
// ============================================================

export const portsApi = {
  list: () => api.get('/ports'),
  get: (code: string) => api.get(`/ports/${code}`),
}

// ============================================================
// Routes
// ============================================================

export const routesApi = {
  list: () => api.get('/routes'),
  get: (routeId: string) => api.get(`/routes/${routeId}`),
}

// ============================================================
// Statistics
// ============================================================

export const statisticsApi = {
  global: () => api.get('/statistics/global'),
  vessel: (imo: string) => api.get(`/statistics/vessels/${imo}`),
}

// ============================================================
// Operators
// ============================================================

export const operatorsApi = {
  list: () => api.get('/operators'),
}

// ============================================================
// Analysis
// ============================================================

export const optimizationApi = {
  list: () => api.get('/optimization/results'),
  run: (problem: string, parameters: Record<string, any> = {}) =>
    api.post(`/optimization/run/${encodeURIComponent(problem)}`, { parameters }),
  runAll: (parameters: Record<string, any> = {}) =>
    api.post('/optimization/run-all', { parameters }),
}

export const mlApi = {
  list: () => api.get('/ml/predictions'),
  run: (predictor: string, parameters: Record<string, any> = {}) =>
    api.post(`/ml/run/${encodeURIComponent(predictor)}`, { parameters }),
  runAll: (parameters: Record<string, any> = {}) =>
    api.post('/ml/run-all', { parameters }),
}

export default api
