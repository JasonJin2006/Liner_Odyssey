import { create } from 'zustand'
import type { VesselPosition, PortInfo, RouteSegment, ECAZone, SpatialSelection } from '../types'

interface CesiumStore {
  /** Cesium Viewer 实例引用 */
  viewer: any | null
  /** 是否已初始化完成 */
  ready: boolean

  // ---- 叠加层数据 ----
  vessels: VesselPosition[]
  ports: PortInfo[]
  routes: RouteSegment[]
  ecaZones: ECAZone[]

  // ---- 交互状态 ----
  selectedEntityId: string | null
  cameraTrackId: string | null
  /** 当前聚焦的实体类型: 'vessel' | 'port' | null */
  focusType: 'vessel' | 'port' | 'route' | null
  selectedEntity: SpatialSelection | null

  // ---- 图层可见性 ----
  showVessels: boolean
  showPorts: boolean
  showVesselLabels: boolean
  showPortLabels: boolean
  showRoutes: boolean
  showECA: boolean
  showHeatmap: boolean

  // ---- 数据链路状态 ----
  lastDataRefreshAt: string
  lastDataError: string | null

  // ---- Actions ----
  setViewer: (v: any) => void
  setReady: (v: boolean) => void
  setVessels: (v: VesselPosition[]) => void
  updateVessel: (id: string, pos: Partial<VesselPosition>) => void
  setPorts: (p: PortInfo[]) => void
  setRoutes: (r: RouteSegment[]) => void
  updateRouteWaypoints: (routeId: string, waypoints: [number, number][]) => void
  setEcaZones: (z: ECAZone[]) => void

  setSelectedEntityId: (id: string | null) => void
  setCameraTrackId: (id: string | null) => void
  setFocusType: (t: 'vessel' | 'port' | 'route' | null) => void
  selectEntity: (entity: SpatialSelection | null) => void

  toggleVessels: () => void
  togglePorts: () => void
  toggleVesselLabels: () => void
  togglePortLabels: () => void
  toggleRoutes: () => void
  toggleECA: () => void
  toggleHeatmap: () => void
  resetViewState: () => void
  setDataStatus: (status: { refreshedAt?: string; error?: string | null }) => void
}

export const useCesiumStore = create<CesiumStore>((set) => ({
  viewer: null,
  ready: false,
  vessels: [],
  ports: [],
  routes: [],
  ecaZones: [],
  selectedEntityId: null,
  cameraTrackId: null,
  focusType: null,
  selectedEntity: null,
  showVessels: true,
  showPorts: true,
  showVesselLabels: false,
  showPortLabels: false,
  showRoutes: true,
  showECA: false,
  showHeatmap: false,
  lastDataRefreshAt: '',
  lastDataError: null,

  setViewer: (viewer) => set({ viewer }),
  setReady: (ready) => set({ ready }),
  setVessels: (vessels) => set({ vessels }),
  updateVessel: (id, pos) =>
    set((s) => ({
      vessels: s.vessels.map((v) => (v.vesselId === id ? { ...v, ...pos } : v)),
    })),
  setPorts: (ports) => set({ ports }),
  setRoutes: (routes) => set({ routes }),
  updateRouteWaypoints: (routeId, waypoints) =>
    set((s) => ({
      routes: s.routes.map((route) => (route.id === routeId ? { ...route, waypoints } : route)),
      selectedEntity: s.selectedEntity?.type === 'route' && s.selectedEntity.id === routeId
        ? {
          ...s.selectedEntity,
          data: {
            ...s.selectedEntity.data,
            waypoints: waypoints.length,
            waypointList: waypoints,
          },
        }
        : s.selectedEntity,
    })),
  setEcaZones: (ecaZones) => set({ ecaZones }),

  setSelectedEntityId: (selectedEntityId) => set({ selectedEntityId }),
  setCameraTrackId: (cameraTrackId) => set({ cameraTrackId }),
  setFocusType: (focusType) => set({ focusType }),
  selectEntity: (selectedEntity) => set({
    selectedEntity,
    selectedEntityId: selectedEntity?.id ?? null,
    focusType: selectedEntity?.type === 'vessel' || selectedEntity?.type === 'port' || selectedEntity?.type === 'route'
      ? selectedEntity.type
      : null,
  }),

  toggleVessels: () => set((s) => ({ showVessels: !s.showVessels })),
  togglePorts: () => set((s) => ({ showPorts: !s.showPorts })),
  toggleVesselLabels: () => set((s) => ({ showVesselLabels: !s.showVesselLabels })),
  togglePortLabels: () => set((s) => ({ showPortLabels: !s.showPortLabels })),
  toggleRoutes: () => set((s) => ({ showRoutes: !s.showRoutes })),
  toggleECA: () => set((s) => ({ showECA: !s.showECA })),
  toggleHeatmap: () => set((s) => ({ showHeatmap: !s.showHeatmap })),
  resetViewState: () => set({ selectedEntity: null, selectedEntityId: null, cameraTrackId: null, focusType: null }),
  setDataStatus: ({ refreshedAt, error }) => set((s) => ({
    lastDataRefreshAt: refreshedAt ?? s.lastDataRefreshAt,
    lastDataError: error === undefined ? s.lastDataError : error,
  })),
}))
