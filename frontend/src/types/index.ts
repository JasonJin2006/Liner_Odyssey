// ============================================================
// Shared Types
// ============================================================

export interface Alert {
  id: string
  type: 'info' | 'warning' | 'error'
  message: string
  time: string
}

export interface SimState {
  status: 'stopped' | 'running' | 'paused' | 'finished'
  simTime: { hours: number; days: number; speed: number }
  backendAvailable: boolean
}

export interface VesselPosition {
  vesselId: string
  name: string
  longitude: number
  latitude: number
  heading: number
  speed: number
  status: string
}

export interface PortInfo {
  id: string
  name: string
  longitude: number
  latitude: number
  region: string
  congestion: number
  vesselsAtBerth: number
}

export interface RouteSegment {
  id: string
  fromPort: string
  toPort: string
  waypoints: [number, number][]
  active: boolean
  name?: string
  vesselCount?: number
  utilization?: number
}

export interface ECAZone {
  id: string
  regionName: string
  boundaries: [number, number][]
  active: boolean
}

export interface SimEvent {
  id: string
  type: string
  time: string
  vesselId?: string
  portId?: string
  message: string
  severity: 'info' | 'warning' | 'error' | 'critical'
  /** 后端扩展字段 */
  simTimeHours?: number
  simTimeDays?: number
  source?: string
  data?: Record<string, any>
}

export interface SpatialSelection {
  type: 'vessel' | 'port' | 'route' | 'alert'
  id: string
  title: string
  data: Record<string, any>
}

export interface OptimizationResult {
  problem: string
  status: string
  objective: number | string
  timestamp: string
  variables: Record<string, any>
  description?: string
  parameters?: any[]
  success?: boolean
  message?: string
  runnable?: boolean
  solver?: string
  world_model?: string
  world_scope?: Record<string, any>
  objective_description?: string
  simulation_inputs?: Record<string, any>
  solve_time_seconds?: number
  scenario?: Record<string, number>
  lineage?: Record<string, any>
}

export interface MLPrediction {
  predictor: string
  prediction: number
  confidence: number
  timestamp: string
  features: Record<string, any> | any[]
  description?: string
  success?: boolean
  message?: string
  runnable?: boolean
  world_model?: string
  world_scope?: Record<string, any>
  predictions?: Record<string, any>
  task?: string
  feature_importance?: Record<string, number>
  model_info?: Record<string, any>
  execution_time_seconds?: number
  scenario?: Record<string, number>
  lineage?: Record<string, any>
}

export interface AnalysisWorld {
  ports?: number
  routes?: number
  vessels?: number
  data_mode?: string
  data_freshness?: string
  source_note?: string
  data_sources?: string[]
  scenario_defaults?: Record<string, number>
  analysis_truth_level?: Record<string, any>
  primary_route?: string | Record<string, any>
  primary_vessel?: string | Record<string, any>
  coverage?: Record<string, string[]>
  [key: string]: any
}

/** 右面板当前激活的 Tab */
export type RightTab = 'dashboard' | 'events' | 'analysis' | 'details'

/** 分页符 */
export const ITEMS_PER_PAGE = 20
