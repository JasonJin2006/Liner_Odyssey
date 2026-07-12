import { useEffect, useRef, useCallback } from 'react'
import { useSimulationStore } from '../stores/simulationStore'
import { useAlertStore } from '../stores/alertStore'
import { useGlobalStore } from '../stores/globalStore'
import { useVesselStore } from '../stores/vesselStore'
import { usePortStore } from '../stores/portStore'
import { useCesiumStore } from '../stores/cesiumStore'
import { healthApi, simulationApi } from '../api/client'
import api from '../api/client'
import type { SimEvent, OptimizationResult, MLPrediction, RouteSegment } from '../types'

const WS_BASE = `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/api/v1/ws`

// 高频事件类型的降频间隔（ms）——避免 SIM_TICK 等高频事件冲垮列表
const THROTTLED_EVENTS: Record<string, number> = {
  SIM_TICK: 5000,
  VESSEL_AT_SEA: 3000,
}

type PortCoordinate = {
  longitude: number
  latitude: number
  name: string
}

type LonLat = [number, number]
const ROUTE_OVERRIDE_STORAGE_KEY = 'liner-odyssey-route-overrides'

const SEA_GATES: Record<string, LonLat> = {
  malacca: [101.18, 2.25],
  taiwanStraitNorth: [121.35, 25.3],
  taiwanStraitSouth: [118.35, 22.45],
  southChinaSeaNorth: [114.0, 19.2],
  southChinaSeaSouth: [109.0, 8.5],
  eastChinaSea: [128.5, 30.5],
  sriLankaSouth: [80.1, 5.65],
  hormuz: [56.45, 26.45],
  babElMandeb: [43.35, 12.6],
  suezSouth: [32.56, 29.9],
  suezNorth: [32.34, 31.25],
  gibraltar: [-5.35, 36.0],
  panamaPacific: [-79.92, 8.9],
  panamaAtlantic: [-79.55, 9.35],
  capeGoodHope: [18.45, -34.35],
  northPacificWest: [150.0, 35.5],
  northPacificEast: [-145.0, 39.0],
  northAtlanticEast: [-10.0, 49.0],
  northAtlanticWest: [-48.0, 43.0],
  westAfrica: [-10.0, 12.0],
  southAtlantic: [-18.0, -28.0],
}

const ASIA = new Set(['CN', 'HK', 'JP', 'KR', 'VN', 'SG', 'MY', 'ID'])
const EUROPE = new Set(['BE', 'DE', 'ES', 'FR', 'GB', 'GR', 'IT', 'NL', 'TR'])
const NW_EUROPE = new Set(['BE', 'DE', 'FR', 'GB', 'NL'])
const MIDDLE_EAST = new Set(['AE', 'OM', 'SA'])
const US_WEST = new Set(['USLAX', 'USLGB', 'USSEA'])
const US_EAST = new Set(['USNYC', 'USNOR', 'USSAV', 'USCHS'])
const SOUTH_AMERICA = new Set(['AR', 'BR', 'CL', 'PE'])
const AFRICA = new Set(['CI', 'MG', 'NG', 'ZA'])
const MALACCA_LOCAL = new Set(['ID', 'MY', 'SG'])

function codeCountry(code: string): string {
  return code.slice(0, 2).toUpperCase()
}

function appendWaypoint(target: LonLat[], point: LonLat) {
  const last = target[target.length - 1]
  if (last && Math.abs(last[0] - point[0]) < 0.001 && Math.abs(last[1] - point[1]) < 0.001) return
  target.push(point)
}

function getRouteWaypointOverrides(): Record<string, LonLat[]> {
  try {
    const raw = window.localStorage.getItem(ROUTE_OVERRIDE_STORAGE_KEY)
    if (!raw) return {}
    const parsed = JSON.parse(raw)
    if (!parsed || typeof parsed !== 'object') return {}
    return Object.fromEntries(
      Object.entries(parsed).filter(([, value]) => (
        Array.isArray(value)
        && value.length >= 2
        && value.every((item) => (
          Array.isArray(item)
          && item.length === 2
          && typeof item[0] === 'number'
          && typeof item[1] === 'number'
        ))
      )),
    ) as Record<string, LonLat[]>
  } catch {
    return {}
  }
}

function isNorthWestEurope(code: string): boolean {
  return NW_EUROPE.has(codeCountry(code))
}

function seaLegWaypoints(originCode: string, destinationCode: string): LonLat[] {
  const originCountry = codeCountry(originCode)
  const destinationCountry = codeCountry(destinationCode)
  const originAsia = ASIA.has(originCountry)
  const destinationAsia = ASIA.has(destinationCountry)
  const originEurope = EUROPE.has(originCountry)
  const destinationEurope = EUROPE.has(destinationCountry)
  const originMiddleEast = MIDDLE_EAST.has(originCountry)
  const destinationMiddleEast = MIDDLE_EAST.has(destinationCountry)
  const originSouthAmerica = SOUTH_AMERICA.has(originCountry)
  const destinationSouthAmerica = SOUTH_AMERICA.has(destinationCountry)
  const originAfrica = AFRICA.has(originCountry)
  const destinationAfrica = AFRICA.has(destinationCountry)
  const gates: (keyof typeof SEA_GATES)[] = []

  if (US_WEST.has(originCode) && US_EAST.has(destinationCode)) {
    return [SEA_GATES.panamaPacific, SEA_GATES.panamaAtlantic]
  }
  if (US_EAST.has(originCode) && US_WEST.has(destinationCode)) {
    return [SEA_GATES.panamaAtlantic, SEA_GATES.panamaPacific]
  }

  if ((originAsia && destinationEurope) || (originEurope && destinationAsia)) {
    if (!MALACCA_LOCAL.has(originCountry) && !MALACCA_LOCAL.has(destinationCountry)) {
      gates.push('southChinaSeaNorth', 'southChinaSeaSouth')
    }
    gates.push('malacca', 'sriLankaSouth', 'babElMandeb', 'suezSouth', 'suezNorth')
    if (isNorthWestEurope(originCode) || isNorthWestEurope(destinationCode)) gates.push('gibraltar')
    return originEurope ? gates.reverse().map((gate) => SEA_GATES[gate]) : gates.map((gate) => SEA_GATES[gate])
  }

  if ((originAsia && destinationMiddleEast) || (originMiddleEast && destinationAsia)) {
    if (!MALACCA_LOCAL.has(originCountry) && !MALACCA_LOCAL.has(destinationCountry)) {
      gates.push('southChinaSeaNorth', 'southChinaSeaSouth')
    }
    if (originAsia || destinationAsia) gates.push('malacca')
    gates.push('sriLankaSouth')
    if (originCode.startsWith('AE') || destinationCode.startsWith('AE')) gates.push('hormuz')
    if (originCode === 'SAJED' || destinationCode === 'SAJED') gates.push('babElMandeb')
    return originMiddleEast ? gates.reverse().map((gate) => SEA_GATES[gate]) : gates.map((gate) => SEA_GATES[gate])
  }

  if (originAsia && destinationAsia) {
    if (originCountry === 'CN' && destinationCountry === 'CN' && (originCode === 'CNSNZ' || destinationCode === 'CNSNZ')) {
      const coastalGates: LonLat[] = [SEA_GATES.taiwanStraitNorth, SEA_GATES.taiwanStraitSouth]
      return originCode === 'CNSNZ' ? coastalGates.reverse() : coastalGates
    }
    if ((originCountry === 'CN' || originCountry === 'HK' || originCountry === 'VN') && ['SG', 'MY', 'ID'].includes(destinationCountry)) {
      return [SEA_GATES.southChinaSeaNorth, SEA_GATES.southChinaSeaSouth, SEA_GATES.malacca]
    }
    if ((destinationCountry === 'CN' || destinationCountry === 'HK' || destinationCountry === 'VN') && ['SG', 'MY', 'ID'].includes(originCountry)) {
      return [SEA_GATES.malacca, SEA_GATES.southChinaSeaSouth, SEA_GATES.southChinaSeaNorth]
    }
    if (['JP', 'KR'].includes(originCountry) && ['CN', 'HK'].includes(destinationCountry)) {
      return [SEA_GATES.eastChinaSea, SEA_GATES.taiwanStraitNorth]
    }
    if (['JP', 'KR'].includes(destinationCountry) && ['CN', 'HK'].includes(originCountry)) {
      return [SEA_GATES.taiwanStraitNorth, SEA_GATES.eastChinaSea]
    }
  }

  if ((originMiddleEast && destinationEurope) || (originEurope && destinationMiddleEast)) {
    if (originCode.startsWith('AE') || destinationCode.startsWith('AE')) gates.push('hormuz')
    gates.push('babElMandeb', 'suezSouth', 'suezNorth')
    if (isNorthWestEurope(originCode) || isNorthWestEurope(destinationCode)) gates.push('gibraltar')
    return originEurope ? gates.reverse().map((gate) => SEA_GATES[gate]) : gates.map((gate) => SEA_GATES[gate])
  }

  if ((ASIA.has(originCountry) && US_WEST.has(destinationCode)) || (US_WEST.has(originCode) && ASIA.has(destinationCountry))) {
    gates.push('northPacificWest', 'northPacificEast')
    return US_WEST.has(originCode) ? gates.reverse().map((gate) => SEA_GATES[gate]) : gates.map((gate) => SEA_GATES[gate])
  }

  if ((originEurope && US_EAST.has(destinationCode)) || (US_EAST.has(originCode) && destinationEurope)) {
    gates.push('northAtlanticEast', 'northAtlanticWest')
    return US_EAST.has(originCode) ? gates.reverse().map((gate) => SEA_GATES[gate]) : gates.map((gate) => SEA_GATES[gate])
  }

  if ((originEurope && destinationAfrica) || (originAfrica && destinationEurope)) {
    gates.push('gibraltar', 'westAfrica', 'capeGoodHope')
    return originAfrica ? gates.reverse().map((gate) => SEA_GATES[gate]) : gates.map((gate) => SEA_GATES[gate])
  }

  if ((originAfrica && destinationAsia) || (originAsia && destinationAfrica)) {
    gates.push('capeGoodHope', 'sriLankaSouth', 'malacca')
    return originAsia ? gates.reverse().map((gate) => SEA_GATES[gate]) : gates.map((gate) => SEA_GATES[gate])
  }

  if ((originMiddleEast && destinationSouthAmerica) || (originSouthAmerica && destinationMiddleEast)) {
    gates.push('hormuz', 'sriLankaSouth', 'capeGoodHope', 'southAtlantic')
    return originSouthAmerica ? gates.reverse().map((gate) => SEA_GATES[gate]) : gates.map((gate) => SEA_GATES[gate])
  }

  return []
}

function buildSeaRouteWaypoints(route: any, portByCode: Map<string, PortCoordinate>): LonLat[] {
  const legs = Array.isArray(route.legs) && route.legs.length > 0
    ? route.legs.map((leg: any) => [leg.origin_port, leg.destination_port])
    : (Array.isArray(route.rotation) ? route.rotation.slice(0, -1).map((code: string, index: number) => [code, route.rotation[index + 1]]) : [])

  const points: LonLat[] = []
  for (const [originCode, destinationCode] of legs) {
    const origin = portByCode.get(originCode)
    const destination = portByCode.get(destinationCode)
    if (!origin || !destination) continue

    appendWaypoint(points, [origin.longitude, origin.latitude])
    seaLegWaypoints(originCode, destinationCode).forEach((point) => appendWaypoint(points, point))
    appendWaypoint(points, [destination.longitude, destination.latitude])
  }
  return points
}

function mergeAnalysisItems<T extends Record<string, any>>(current: T[], incoming: T[], key: keyof T): T[] {
  const currentByKey = new Map(current.map((item) => [item[key], item]))
  const incomingKeys = new Set(incoming.map((item) => item[key]))

  const merged = incoming.map((item) => {
    const existing = currentByKey.get(item[key])
    if (!existing) return item
    return { ...item, ...existing }
  })

  current.forEach((item) => {
    if (!incomingKeys.has(item[key])) merged.push(item)
  })

  return merged
}

/**
 * DataFetcher — 纯数据层组件，不渲染 UI。
 *
 * 职责：
 *  1. 后端健康检查
 *  2. 仿真状态轮询（状态、时间）
 *  3. 仿真事件 WebSocket 实时推送 + 降频
 *  4. 实体列表定期刷新（船舶、港口、航线）
 *  5. 优化 & ML 结果定期刷新（运行时每 30s）
 *
 * 所有数据写入对应的 zustand stores。
 */
export default function DataFetcher() {
  const pollRef = useRef<number | null>(null)
  const wsRef = useRef<WebSocket | null>(null)
  const wsReconnectRef = useRef<number | null>(null)
  const throttledRef = useRef<Record<string, number>>({})

  // ---- simulationStore ----
  const setOnline = useSimulationStore((s) => s.setOnline)
  const setStatus = useSimulationStore((s) => s.setStatus)
  const setSimTime = useSimulationStore((s) => s.setSimTime)
  const setBackendAvailable = useSimulationStore((s) => s.setBackendAvailable)

  // ---- alertStore ----
  const addAlert = useAlertStore((s) => s.addAlert)

  // ---- globalStore ----
  const addSimEvent = useGlobalStore((s) => s.addSimEvent)
  const setOptimizationResults = useGlobalStore((s) => s.setOptimizationResults)
  const setMLPredictions = useGlobalStore((s) => s.setMLPredictions)
  const setAnalysisWorld = useGlobalStore((s) => s.setAnalysisWorld)
  const setAnalysisLoading = useGlobalStore((s) => s.setAnalysisLoading)
  const setGlobalStats = (d: any) => useGlobalStore.setState({ globalStats: d })

  // ---- vesselStore ----
  const setVessels = useVesselStore((s) => s.setVessels)

  // ---- portStore ----
  const setPorts = usePortStore((s) => s.setPorts)

  // ---- cesiumStore ----
  const setRoutes = useCesiumStore((s) => s.setRoutes)

  // ============================================================
  // 转化工具
  // ============================================================

  const toSimEvent = useCallback((raw: any): SimEvent => ({
    id: raw.id ?? `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
    type: raw.type ?? 'unknown',
    message: raw.message ?? '',
    severity: _mapSeverity(raw.severity),
    time: raw.time ?? raw.real_time ?? new Date().toISOString(),
    vesselId: raw.vessel_id,
    portId: raw.port_id,
    simTimeHours: raw.sim_time_hours,
    simTimeDays: raw.sim_time_days,
    source: raw.source,
    data: raw.data,
  }), [])

  const _mapSeverity = (s: string): SimEvent['severity'] => {
    if (s === 'critical' || s === 'error') return s
    if (s === 'warning') return 'warning'
    return 'info'
  }

  /** 检查事件是否需要降频（避免 SIM_TICK 等高频事件淹没列表） */
  const shouldThrottle = useCallback((type: string): boolean => {
    const interval = THROTTLED_EVENTS[type]
    if (!interval) return false
    const now = Date.now()
    const last = throttledRef.current[type] ?? 0
    if (now - last < interval) return true
    throttledRef.current[type] = now
    return false
  }, [])

  /** 安全的数组提取 — 兼容后端返回的各种格式 */
  const extractArray = (data: any, key?: string): any[] => {
    if (!data) return []
    if (Array.isArray(data)) return data
    if (key && Array.isArray(data[key])) return data[key]
    for (const k of ['items', 'data', 'results', 'records', 'vessels', 'ports', 'routes']) {
      if (Array.isArray(data[k])) return data[k]
    }
    return []
  }

  // ============================================================
  // WebSocket 实时事件连接
  // ============================================================

  const connectWebSocket = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return

    try {
      const ws = new WebSocket(WS_BASE)
      wsRef.current = ws

      ws.onopen = () => {
        addAlert('info', 'WebSocket 实时事件连接已建立')
      }

      ws.onmessage = (event) => {
        try {
          const raw = JSON.parse(event.data)
          // 跳过 ping/pong 等非事件消息
          if (!raw.type || raw.type === 'pong') return

          // 对高频事件降频
          if (shouldThrottle(raw.type)) return

          const simEvent = toSimEvent(raw)
          addSimEvent(simEvent)

          const eventData = raw.data ?? {}
          if (raw.type === 'VESSEL_AT_SEA' && simEvent.vesselId) {
            const longitude = eventData.longitude ?? eventData.lon
            const latitude = eventData.latitude ?? eventData.lat
            if (typeof longitude === 'number' && typeof latitude === 'number') {
              const patch = {
                speed: eventData.speed ?? 0,
                status: 'at_sea',
                position: {
                  longitude,
                  latitude,
                  heading: eventData.heading ?? 0,
                },
              }
              useVesselStore.getState().updateVessel(simEvent.vesselId, patch)
              useCesiumStore.getState().updateVessel(simEvent.vesselId, {
                longitude,
                latitude,
                speed: eventData.speed ?? 0,
                heading: eventData.heading ?? 0,
                status: 'at_sea',
              })
            }
          }

          if ((raw.type === 'VESSEL_ARRIVE' || raw.type === 'VESSEL_DEPART') && simEvent.vesselId) {
            useVesselStore.getState().updateVessel(simEvent.vesselId, {
              status: raw.type === 'VESSEL_ARRIVE' ? 'in_port' : 'at_sea',
              voyage: eventData.port_code ?? eventData.destination_port ?? '',
            })
            useCesiumStore.getState().updateVessel(simEvent.vesselId, {
              status: raw.type === 'VESSEL_ARRIVE' ? 'in_port' : 'at_sea',
            })
          }

          if (raw.type === 'PORT_CONGESTION_CHANGE' && simEvent.portId) {
            const congestion = eventData.congestion_factor ?? eventData.congestion
            if (typeof congestion === 'number') {
              usePortStore.getState().updatePort(simEvent.portId, {
                congestion,
                status: congestion > 1.5 ? 'congested' : 'active',
              })
              const state = useCesiumStore.getState()
              state.setPorts(state.ports.map((port) => (
                port.id === simEvent.portId
                  ? { ...port, congestion }
                  : port
              )))
            }
          }
        } catch {
          // JSON 解析失败，忽略
        }
      }

      ws.onclose = () => {
        wsRef.current = null
        // 自动重连（5 秒后）
        wsReconnectRef.current = window.setTimeout(() => {
          connectWebSocket()
        }, 5000)
      }

      ws.onerror = () => {
        // onclose 会随后触发，不需要额外处理
      }
    } catch {
      // 连接失败，5 秒后重试
      wsReconnectRef.current = window.setTimeout(() => {
        connectWebSocket()
      }, 5000)
    }
  }, [addAlert, toSimEvent, shouldThrottle])

  const disconnectWebSocket = useCallback(() => {
    if (wsReconnectRef.current) {
      clearTimeout(wsReconnectRef.current)
      wsReconnectRef.current = null
    }
    if (wsRef.current) {
      wsRef.current.onclose = null
      wsRef.current.close()
      wsRef.current = null
    }
  }, [])

  // ============================================================
  // 核心轮询
  // ============================================================

  const poll = useCallback(async () => {
    try {
      // --- 并行: 仿真状态 + 统计 ---
      const [stateRes, statsRes] = await Promise.all([
        simulationApi.getState(),
        api.get('/statistics/global').catch(() => ({ data: null })),
      ])

      // 实体列表（容忍失败）
      const [vesselListRes, portListRes, routeListRes] = await Promise.all([
        api.get('/vessels').catch(() => ({ data: null })),
        api.get('/ports').catch(() => ({ data: null })),
        api.get('/routes').catch(() => ({ data: null })),
      ])

      // ---- 1. 仿真状态 ----
      const d = stateRes.data
      setStatus(d?.status ?? 'stopped')
      if (d?.sim_time) {
        setSimTime({
          hours: d.sim_time.hours ?? 0,
          days: d.sim_time.days ?? 0,
          speed: d.sim_time.speed ?? 1,
        })
      }
      setBackendAvailable(true)

      // 我们不在此处通过轮询拉取事件 —— 事件通过 WebSocket 实时推送
      // 轮询仅拉取 REST 事件作为初始化历史
      // 但仅在 WS 未连接或列表为空时做一次
      // 注：历史事件由引擎启动时的事件填充

      const hasVesselResponse = vesselListRes?.data != null
      const hasPortResponse = portListRes?.data != null
      const hasRouteResponse = routeListRes?.data != null
      const vesselData = extractArray(vesselListRes?.data, 'vessels')
      const portData = extractArray(portListRes?.data, 'ports')
      const routeData = extractArray(routeListRes?.data, 'routes')
      const portByCode = new Map(
        portData.map((p: any) => [
          p.port_id ?? p.id ?? p.code,
          {
            longitude: p.longitude ?? p.position?.longitude ?? 0,
            latitude: p.latitude ?? p.position?.latitude ?? 0,
            name: p.name ?? '',
          },
        ]),
      )
      if (portByCode.size === 0) {
        useCesiumStore.getState().ports.forEach((p) => {
          portByCode.set(p.id, {
            longitude: p.longitude,
            latitude: p.latitude,
            name: p.name,
          })
        })
      }

      // ---- 3. 船舶 ----
      const normalizedVessels = vesselData.map((v: any) => {
        const currentPort = v.current_port_code ? portByCode.get(v.current_port_code) : null
        const longitude = v.current_lon ?? v.position?.longitude ?? currentPort?.longitude ?? 0
        const latitude = v.current_lat ?? v.position?.latitude ?? currentPort?.latitude ?? 0
        const speed = v.current_speed ?? v.speed ?? v.design_speed_knots ?? 0
        const status = String(v.status ?? 'unknown').toLowerCase()

        return {
          id: v.vessel_id ?? v.id ?? v.imo,
          mmsi: v.mmsi,
          name: v.name ?? '',
          type: v.type ?? v.vessel_type ?? '',
          capacity: v.capacity ?? v.capacity_teu ?? 0,
          speed,
          fuelConsumption: v.fuel_consumption ?? v.fuel_consumption_at_design ?? 0,
          status,
          position: {
            longitude,
            latitude,
            heading: v.heading ?? v.position?.heading ?? 0,
          },
          voyage: v.voyage ?? v.current_port_code ?? '',
          eta: v.eta ?? '',
          fuelLevel: v.fuel_level ?? 0,
        }
      })

      if (hasVesselResponse && normalizedVessels.length > 0) {
        setVessels(
          normalizedVessels,
        )
        useCesiumStore.getState().setVessels(
          normalizedVessels.map((v: any) => ({
            vesselId: v.id,
            name: v.name ?? '',
            status: v.status ?? 'unknown',
            longitude: v.position.longitude,
            latitude: v.position.latitude,
            heading: v.position.heading,
            speed: v.speed,
          })),
        )
      }

      // ---- 4. 港口 ----
      if (hasPortResponse && portData.length > 0) {
        setPorts(
          portData.map((p: any) => ({
          id: p.port_id ?? p.id ?? p.code,
          name: p.name ?? '',
          region: p.region ?? '',
          position: {
            longitude: p.longitude ?? p.position?.longitude ?? 0,
            latitude: p.latitude ?? p.position?.latitude ?? 0,
          },
          congestion: p.congestion_factor ?? p.congestion ?? 0,
          berthUtilization: p.berth_utilization ?? 0,
          waitingVessels: p.waiting_vessels ?? 0,
          status: p.status ?? 'active',
          })),
        )
        // ---- 4b. Cesium港口数据（PortInfo 格式，带平展的 lat/lng） ----
        // cesiumStore.ports 需要的是 PortInfo[]，和 portStore 不同格式
        const cesiumPorts = portData.map((p: any) => ({
          id: p.port_id ?? p.id ?? p.code,
          name: p.name ?? '',
          longitude: p.longitude ?? p.position?.longitude ?? 0,
          latitude: p.latitude ?? p.position?.latitude ?? 0,
          region: p.region ?? '',
          congestion: p.congestion_factor ?? p.congestion ?? 0,
          vesselsAtBerth: p.total_berths ?? p.vesselsAtBerth ?? 0,
        }))
        useCesiumStore.getState().setPorts(cesiumPorts)
      }

      // ---- 5. 航线 ----
      const routeSegments: RouteSegment[] = routeData
        .map((r: any): RouteSegment | null => {
          const seaWaypoints = buildSeaRouteWaypoints(r, portByCode)
          if (seaWaypoints.length >= 2) {
            const rotation = Array.isArray(r.rotation) ? r.rotation : []
            return {
              id: r.id,
              name: r.name,
              fromPort: r.fromPort ?? rotation[0] ?? seaWaypoints[0]?.join(',') ?? '',
              toPort: r.toPort ?? rotation[rotation.length - 1] ?? seaWaypoints[seaWaypoints.length - 1]?.join(',') ?? '',
              waypoints: seaWaypoints,
              active: r.active ?? true,
            }
          }

          if (Array.isArray(r.waypoints) && r.waypoints.length >= 2) {
            return {
              id: r.id,
              name: r.name,
              fromPort: r.fromPort ?? r.rotation?.[0] ?? '',
              toPort: r.toPort ?? r.rotation?.[r.rotation.length - 1] ?? '',
              waypoints: r.waypoints.map(([lng, lat]: [number, number]) => [lng, lat]),
              active: r.active ?? true,
            }
          }

          const rotation = Array.isArray(r.rotation) ? r.rotation : []
          const waypoints = rotation
            .map((code: string) => portByCode.get(code))
            .filter(Boolean)
            .map((p: any): [number, number] => [p.longitude, p.latitude])

          if (waypoints.length < 2) return null

          return {
            id: r.id,
            name: r.name,
            fromPort: rotation[0] ?? '',
            toPort: rotation[rotation.length - 1] ?? '',
            waypoints,
            active: true,
          }
        })
        .filter((route: RouteSegment | null): route is RouteSegment => route !== null)
      if (hasRouteResponse && routeSegments.length > 0) {
        const routeOverrides = getRouteWaypointOverrides()
        setRoutes(routeSegments.map((route) => (
          routeOverrides[route.id]
            ? { ...route, waypoints: routeOverrides[route.id] }
            : route
        )))
      }
      useCesiumStore.getState().setDataStatus({
        refreshedAt: new Date().toISOString(),
        error: null,
      })

      // ---- 6. 全局统计 ----
      if (statsRes?.data) setGlobalStats(statsRes.data)

      const running = d?.status === 'running'
      const liveAis = vesselListRes?.data?.position_source === 'aisstream'
      pollRef.current = window.setTimeout(poll, liveAis ? 3000 : running ? 1000 : 5000)
    } catch (error) {
      useCesiumStore.getState().setDataStatus({
        error: error instanceof Error ? error.message : '实体数据刷新失败',
      })
      pollRef.current = window.setTimeout(poll, 5000)
    }
  }, [
    setStatus, setSimTime, setBackendAvailable,
    setVessels, setPorts, setRoutes,
  ])

  // ============================================================
  // 优化 & ML — 每隔 30 秒刷新一次（仿真运行时）
  // ============================================================

  const analysisPollRef = useRef<number | null>(null)

  const fetchAnalysis = useCallback(async () => {
    setAnalysisLoading(true)
    try {
      const [optRes, mlRes] = await Promise.all([
        api.get('/optimization/results').catch(() => ({ data: null })),
        api.get('/ml/predictions').catch(() => ({ data: null })),
      ])

      // 优化结果映射
      if (optRes?.data?.results) {
        const results: OptimizationResult[] = optRes.data.results.map((r: any) => ({
          problem: r.problem ?? r.name ?? 'unknown',
          status: r.status ?? 'registered',
          objective: typeof r.objective === 'number' || typeof r.objective === 'string' ? r.objective : 0,
          timestamp: r.timestamp ?? new Date().toISOString(),
          variables: r.variables ?? {},
          description: r.description ?? '',
          parameters: r.parameters ?? [],
          success: r.success,
          message: r.message,
          runnable: r.runnable,
          solver: r.solver,
          world_model: r.world_model,
          world_scope: r.world_scope,
          objective_description: r.objective_description,
          simulation_inputs: r.simulation_inputs,
          solve_time_seconds: r.solve_time_seconds,
          scenario: r.scenario,
          lineage: r.lineage,
        }))
        setOptimizationResults(mergeAnalysisItems(useGlobalStore.getState().optimizationResults, results, 'problem'))
      }
      if (optRes?.data?.world) setAnalysisWorld(optRes.data.world)

      // ML 预测映射
      if (mlRes?.data?.predictions) {
        const predictions: MLPrediction[] = mlRes.data.predictions.map((p: any) => ({
          predictor: p.predictor ?? p.name ?? 'unknown',
          prediction: typeof p.prediction === 'number' ? p.prediction : 0,
          confidence: typeof p.confidence === 'number' ? p.confidence : 0.5,
          timestamp: p.timestamp ?? new Date().toISOString(),
          features: p.features ?? {},
          description: p.description ?? '',
          success: p.success,
          message: p.message,
          runnable: p.runnable,
          world_model: p.world_model,
          world_scope: p.world_scope,
          predictions: p.predictions,
          task: p.task,
          feature_importance: p.feature_importance,
          model_info: p.model_info,
          execution_time_seconds: p.execution_time_seconds,
          scenario: p.scenario,
          lineage: p.lineage,
        }))
        setMLPredictions(mergeAnalysisItems(useGlobalStore.getState().mlPredictions, predictions, 'predictor'))
      }
      if (mlRes?.data?.world) setAnalysisWorld(mlRes.data.world)
    } finally {
      setAnalysisLoading(false)
    }
  }, [setOptimizationResults, setMLPredictions, setAnalysisWorld, setAnalysisLoading])

  // ============================================================
  // 初始化
  // ============================================================

  useEffect(() => {
    let cancelled = false
    const refreshOnWorldModeChange = () => {
      if (pollRef.current) {
        clearTimeout(pollRef.current)
        pollRef.current = null
      }
      poll()
      fetchAnalysis()
    }

    async function init() {
      try {
        await healthApi.check()
        if (cancelled) return
        setOnline(true)
        setBackendAvailable(true)
        addAlert('info', '后端连接成功')

        // 启动 REST 轮询
        poll()

        // 连接 WebSocket 实时事件
        connectWebSocket()

        // 首次获取分析数据
        fetchAnalysis()

        // 设置分析数据定期轮询（每 30 秒，无论运行状态）
        analysisPollRef.current = window.setInterval(fetchAnalysis, 30000)
      } catch {
        if (cancelled) return
        setOnline(false)
        addAlert('error', '后端服务不可用')
      }
    }

    init()
    window.addEventListener('liner-odyssey-world-mode-change', refreshOnWorldModeChange)
    return () => {
      cancelled = true
      window.removeEventListener('liner-odyssey-world-mode-change', refreshOnWorldModeChange)
      if (pollRef.current) clearTimeout(pollRef.current)
      if (analysisPollRef.current) clearInterval(analysisPollRef.current)
      disconnectWebSocket()
    }
  }, [
    addAlert, setOnline, setBackendAvailable,
    poll, connectWebSocket, disconnectWebSocket, fetchAnalysis,
  ])

  return null
}
