import { useRef, useEffect, useMemo, useState } from 'react'
import { Viewer, type CesiumComponentRef } from 'resium'
import {
  Cartesian2,
  type Viewer as CesiumViewer,
  buildModuleUrl,
  Cartesian3,
  ClockRange,
  ClockStep,
  Color,
  ImageryLayer,
  JulianDate,
  SceneMode,
  ScreenSpaceEventHandler,
  ScreenSpaceEventType,
  TileMapServiceImageryProvider,
  UrlTemplateImageryProvider,
} from 'cesium'
import { useCesiumStore } from '../../stores/cesiumStore'
import { useSimulationStore } from '../../stores/simulationStore'
import VesselLayer from './layers/VesselLayer'
import PortLayer from './layers/PortLayer'
import RouteLayer from './layers/RouteLayer'
import ECALayer from './layers/ECALayer'
import HeatmapLayer from './layers/HeatmapLayer'
import AlertLayer from './layers/AlertLayer'

const SIM_START_DATE = new Date(Date.UTC(2026, 0, 1, 0, 0, 0))
const LOCAL_EARTH_TEXTURES = 'Assets/Textures/NaturalEarthII'
const HIGH_RES_IMAGERY_URL =
  'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'
const TRACKPAD_PINCH_ZOOM_FACTOR = 0.00135
const MIN_TRACKPAD_ZOOM_AMOUNT = 80
const ENTITY_FOCUS_CAMERA_HEIGHT = 25_000
const MIN_CAMERA_HEIGHT = 6_000
const MAX_CAMERA_HEIGHT = 22_000_000

interface HoverInfo {
  title: string
  type: string
  detail: string
  x: number
  y: number
}

const toggleButtonStyle = (active: boolean): React.CSSProperties => ({
  height: 26,
  borderRadius: 6,
  padding: '0 9px',
  border: `1px solid ${active ? 'rgba(125,211,252,0.58)' : 'rgba(148,163,184,0.16)'}`,
  color: active ? '#e0f2fe' : '#94a3b8',
  background: active ? 'rgba(14,165,233,0.18)' : 'rgba(15,23,42,0.58)',
  fontSize: 11,
  cursor: 'pointer',
})

const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value))

const heightToZoomValue = (height: number) => {
  const min = Math.log(MIN_CAMERA_HEIGHT)
  const max = Math.log(MAX_CAMERA_HEIGHT)
  return clamp(((max - Math.log(clamp(height, MIN_CAMERA_HEIGHT, MAX_CAMERA_HEIGHT))) / (max - min)) * 100, 0, 100)
}

const zoomValueToHeight = (value: number) => {
  const min = Math.log(MIN_CAMERA_HEIGHT)
  const max = Math.log(MAX_CAMERA_HEIGHT)
  return Math.exp(max - (clamp(value, 0, 100) / 100) * (max - min))
}

export default function CesiumView() {
  const viewerRef = useRef<CesiumComponentRef<CesiumViewer>>(null)
  const hasFocusedDataRef = useRef(false)
  const hasInitializedViewerRef = useRef(false)
  const highResLayerRef = useRef<ImageryLayer | null>(null)
  const lastZoomValueRef = useRef(-1)
  const lastMapModeRef = useRef<'3D' | '2D'>('3D')
  const zoomFrameRef = useRef<number | null>(null)
  const baseLayer = useMemo(
    () =>
      ImageryLayer.fromProviderAsync(
        TileMapServiceImageryProvider.fromUrl(buildModuleUrl(LOCAL_EARTH_TEXTURES)),
      ),
    [],
  )
  const {
    setViewer,
    setReady,
    ports,
    routes,
    vessels,
    showVessels,
    showPorts,
    showRoutes,
    showECA,
    showHeatmap,
    toggleVessels,
    togglePorts,
    toggleRoutes,
    toggleECA,
    toggleHeatmap,
    lastDataRefreshAt,
    lastDataError,
    selectEntity,
  } = useCesiumStore()
  const { status, simTime } = useSimulationStore()
  const [cesiumEntityCount, setCesiumEntityCount] = useState(0)
  const [globeReady, setGlobeReady] = useState(false)
  const [imageryQuality, setImageryQuality] = useState('本地底图')
  const [zoomValue, setZoomValue] = useState(0)
  const [mapMode, setMapMode] = useState<'3D' | '2D'>('3D')
  const [searchOpen, setSearchOpen] = useState(false)
  const [searchFocused, setSearchFocused] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [hoverInfo, setHoverInfo] = useState<HoverInfo | null>(null)

  const searchResults = useMemo(() => {
    const query = searchQuery.trim().toLowerCase()
    if (!query) return []
    const vesselResults = vessels
      .filter((vessel) => `${vessel.name} ${vessel.vesselId}`.toLowerCase().includes(query))
      .slice(0, 5)
      .map((vessel) => ({
        key: `vessel-${vessel.vesselId}`,
        type: '船舶',
        title: vessel.name || vessel.vesselId,
        subtitle: `${vessel.speed.toFixed(1)} kn / ${vessel.status}`,
        longitude: vessel.longitude,
        latitude: vessel.latitude,
        select: () => selectEntity({
          type: 'vessel',
          id: vessel.vesselId,
          title: vessel.name || vessel.vesselId,
          data: {
            status: vessel.status,
            speed: vessel.speed,
            heading: vessel.heading,
            longitude: vessel.longitude,
            latitude: vessel.latitude,
          },
        }),
      }))
    const portResults = ports
      .filter((port) => `${port.name} ${port.id} ${port.region}`.toLowerCase().includes(query))
      .slice(0, 5)
      .map((port) => ({
        key: `port-${port.id}`,
        type: '港口',
        title: port.name || port.id,
        subtitle: `${port.region || '未知区域'} / 船舶 ${port.vesselsAtBerth}`,
        longitude: port.longitude,
        latitude: port.latitude,
        select: () => selectEntity({
          type: 'port',
          id: port.id,
          title: port.name || port.id,
          data: {
            region: port.region,
            congestion: port.congestion,
            vesselsAtBerth: port.vesselsAtBerth,
            longitude: port.longitude,
            latitude: port.latitude,
          },
        }),
      }))
    const routeResults = routes
      .filter((route) => `${route.name ?? ''} ${route.id} ${route.fromPort} ${route.toPort}`.toLowerCase().includes(query))
      .slice(0, 5)
      .map((route) => {
        const midpoint = route.waypoints[Math.floor((route.waypoints.length - 1) / 2)] ?? route.waypoints[0] ?? [95, 22]
        return {
          key: `route-${route.id}`,
          type: '航线',
          title: route.name || route.id,
          subtitle: `${route.fromPort} → ${route.toPort}`,
          longitude: midpoint[0],
          latitude: midpoint[1],
          select: () => selectEntity({
            type: 'route',
            id: route.id,
            title: route.name || route.id,
            data: {
              fromPort: route.fromPort,
              toPort: route.toPort,
              vesselCount: route.vesselCount,
              utilization: route.utilization,
            },
          }),
        }
      })
    return [...portResults, ...routeResults, ...vesselResults].slice(0, 10)
  }, [ports, routes, searchQuery, selectEntity, vessels])

  useEffect(() => {
    return () => {
      if (zoomFrameRef.current !== null) window.cancelAnimationFrame(zoomFrameRef.current)
    }
  }, [])

  useEffect(() => {
    const initializeViewer = () => {
      const v = viewerRef.current?.cesiumElement
      if (!v || hasInitializedViewerRef.current) return false

      hasInitializedViewerRef.current = true
      setViewer(v)
      setReady(true)
      const start = JulianDate.fromDate(SIM_START_DATE)
      const stop = JulianDate.addDays(start, 365, new JulianDate())
      v.clock.startTime = start.clone()
      v.clock.stopTime = stop.clone()
      v.clock.currentTime = start.clone()
      v.clock.clockRange = ClockRange.CLAMPED
      v.clock.clockStep = ClockStep.SYSTEM_CLOCK_MULTIPLIER
      v.clock.multiplier = 3600
      v.clock.shouldAnimate = false
      v.scene.backgroundColor = Color.fromCssColorString('#020710')
      v.scene.fog.enabled = false
      v.scene.globe.baseColor = Color.fromCssColorString('#102f45')
      v.scene.globe.depthTestAgainstTerrain = true
      v.scene.screenSpaceCameraController.enableZoom = true
      if (!highResLayerRef.current) {
        const provider = new UrlTemplateImageryProvider({
          url: HIGH_RES_IMAGERY_URL,
          maximumLevel: 19,
          credit: 'Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community',
        })
        provider.errorEvent.addEventListener(() => {
          setImageryQuality('本地底图')
        })
        const highResLayer = v.imageryLayers.addImageryProvider(provider)
        highResLayerRef.current = highResLayer
        setImageryQuality('高清卫星')
      }
      v.timeline?.zoomTo(start, stop)
      // 飞至全球视角，俯瞰所有港口
      v.camera.setView({
        destination: Cartesian3.fromDegrees(95, 22, 18000000),
        orientation: {
          heading: 0,
          pitch: -Math.PI / 2,
          roll: 0,
        },
      })
      return true
    }

    if (initializeViewer()) return

    const id = window.setInterval(() => {
      if (initializeViewer()) window.clearInterval(id)
    }, 50)
    return () => window.clearInterval(id)
  }, [setReady, setViewer])

  useEffect(() => {
    const v = viewerRef.current?.cesiumElement
    const canvas = v?.scene.canvas
    if (!v || !canvas) return

    const handleTrackpadPinch = (event: WheelEvent) => {
      if (!event.ctrlKey && !event.metaKey) return

      event.preventDefault()
      event.stopPropagation()

      const rawDelta = event.deltaMode === WheelEvent.DOM_DELTA_LINE
        ? event.deltaY * 16
        : event.deltaMode === WheelEvent.DOM_DELTA_PAGE
          ? event.deltaY * window.innerHeight
          : event.deltaY
      const cameraHeight = Math.max(v.camera.positionCartographic.height, 1_000)
      const altitudeDamping = Math.min(1, Math.max(0.18, cameraHeight / 1_600_000))
      const zoomRatio = Math.min(
        0.14 * altitudeDamping,
        Math.max(0.002, Math.abs(rawDelta) * TRACKPAD_PINCH_ZOOM_FACTOR * altitudeDamping),
      )
      const amount = Math.max(MIN_TRACKPAD_ZOOM_AMOUNT, cameraHeight * zoomRatio)

      if (rawDelta > 0) {
        v.camera.zoomOut(amount)
      } else {
        v.camera.zoomIn(amount)
      }
    }

    canvas.style.touchAction = 'none'
    canvas.addEventListener('wheel', handleTrackpadPinch, { passive: false, capture: true })
    return () => {
      canvas.removeEventListener('wheel', handleTrackpadPinch, { capture: true })
    }
  }, [globeReady])

  useEffect(() => {
    const v = viewerRef.current?.cesiumElement
    if (!v) return
    const handler = new ScreenSpaceEventHandler(v.scene.canvas)
    handler.setInputAction((movement: { endPosition?: Cartesian2 }) => {
      if (!movement.endPosition) {
        setHoverInfo(null)
        return
      }
      const picked = v.scene.pick(movement.endPosition)
      const rawId = picked?.id?.id
      if (typeof rawId !== 'string') {
        setHoverInfo(null)
        return
      }

      const screenX = movement.endPosition.x + 14
      const screenY = movement.endPosition.y + 14
      if (rawId.startsWith('port-')) {
        const id = rawId.replace('port-', '')
        const port = ports.find((item) => item.id === id)
        setHoverInfo(port ? {
          title: port.name || port.id,
          type: '港口',
          detail: `${port.region || '未知区域'} · 拥堵 ${port.congestion.toFixed(2)} · 在泊 ${port.vesselsAtBerth}`,
          x: screenX,
          y: screenY,
        } : null)
        return
      }
      if (rawId.startsWith('vessel-')) {
        const id = rawId.replace('vessel-', '')
        const vessel = vessels.find((item) => item.vesselId === id)
        setHoverInfo(vessel ? {
          title: vessel.name || vessel.vesselId,
          type: '船舶',
          detail: `${vessel.status} · ${vessel.speed.toFixed(1)} kn · 航向 ${Math.round(vessel.heading)}°`,
          x: screenX,
          y: screenY,
        } : null)
        return
      }
      const routeId = rawId.startsWith('route-label-')
        ? rawId.replace('route-label-', '')
        : rawId.startsWith('route-')
          ? rawId.replace('route-', '')
          : null
      if (routeId) {
        const route = routes.find((item) => item.id === routeId)
        setHoverInfo(route ? {
          title: route.name || route.id,
          type: '航线',
          detail: `${route.fromPort} → ${route.toPort} · 船舶 ${route.vesselCount ?? 0}`,
          x: screenX,
          y: screenY,
        } : null)
        return
      }
      setHoverInfo(null)
    }, ScreenSpaceEventType.MOUSE_MOVE)
    return () => handler.destroy()
  }, [ports, routes, vessels, globeReady])

  useEffect(() => {
    const v = viewerRef.current?.cesiumElement
    if (!v) return

    const syncCameraState = () => {
      const nextZoomValue = heightToZoomValue(v.camera.positionCartographic.height)
      const nextMapMode = v.scene.mode === SceneMode.SCENE2D ? '2D' : '3D'
      if (Math.abs(nextZoomValue - lastZoomValueRef.current) > 0.4) {
        lastZoomValueRef.current = nextZoomValue
        setZoomValue(nextZoomValue)
      }
      if (nextMapMode !== lastMapModeRef.current) {
        lastMapModeRef.current = nextMapMode
        setMapMode(nextMapMode)
      }
    }
    v.scene.postRender.addEventListener(syncCameraState)
    syncCameraState()
    return () => {
      v.scene.postRender.removeEventListener(syncCameraState)
    }
  }, [globeReady])

  useEffect(() => {
    const v = viewerRef.current?.cesiumElement
    if (!v) return
    const start = JulianDate.fromDate(SIM_START_DATE)
    v.clock.currentTime = JulianDate.addHours(start, simTime.hours, new JulianDate())
    v.clock.multiplier = Math.max(1, simTime.speed) * 3600
    v.clock.shouldAnimate = status === 'running'
  }, [simTime.hours, simTime.speed, status])

  useEffect(() => {
    const id = window.setInterval(() => {
      const v = viewerRef.current?.cesiumElement
      if (!v) return
      setCesiumEntityCount(v.entities.values.length)
      if (!globeReady && v.scene.globe.tilesLoaded) setGlobeReady(true)
    }, 1000)
    return () => window.clearInterval(id)
  }, [globeReady])

  useEffect(() => {
    const v = viewerRef.current?.cesiumElement
    if (!v || hasFocusedDataRef.current) return
    if (ports.length === 0 && routes.length === 0 && vessels.length === 0) return

    hasFocusedDataRef.current = true
    window.setTimeout(() => {
      const targets = v.entities.values.filter((entity) => {
        const id = String(entity.id ?? '')
        return id.startsWith('port-') || id.startsWith('route-') || id.startsWith('vessel-')
      })
      if (targets.length > 0) {
        v.flyTo(targets, {
          duration: 1.0,
          offset: {
            heading: 0,
            pitch: -Math.PI / 2,
            range: 16500000,
          },
        })
      } else {
        v.camera.flyTo({
          destination: Cartesian3.fromDegrees(95, 22, 18000000),
          duration: 1.0,
        })
      }
    }, 350)
  }, [ports.length, routes.length, vessels.length])

  const resetCamera = () => {
    const v = viewerRef.current?.cesiumElement
    if (!v) return
    v.camera.flyTo({
      destination: Cartesian3.fromDegrees(95, 22, 18000000),
      duration: 1.2,
    })
  }

  const setCameraHeight = (value: number) => {
    const v = viewerRef.current?.cesiumElement
    if (!v) return
    const cartographic = v.camera.positionCartographic
    const height = zoomValueToHeight(value)
    lastZoomValueRef.current = value
    setZoomValue(value)
    if (zoomFrameRef.current !== null) window.cancelAnimationFrame(zoomFrameRef.current)
    zoomFrameRef.current = window.requestAnimationFrame(() => {
      v.camera.setView({
        destination: Cartesian3.fromRadians(cartographic.longitude, cartographic.latitude, height),
        orientation: {
          heading: v.camera.heading,
          pitch: v.camera.pitch,
          roll: v.camera.roll,
        },
      })
      zoomFrameRef.current = null
    })
  }

  const focusSearchResult = (result: typeof searchResults[number]) => {
    const v = viewerRef.current?.cesiumElement
    if (!v) return
    result.select()
    v.camera.flyTo({
      destination: Cartesian3.fromDegrees(
        result.longitude,
        result.latitude,
        result.type === '航线' ? 650_000 : ENTITY_FOCUS_CAMERA_HEIGHT,
      ),
      orientation: {
        heading: v.camera.heading,
        pitch: -Math.PI / 2,
        roll: 0,
      },
      duration: 0.9,
    })
    setSearchOpen(false)
    setSearchFocused(false)
  }

  const toggleMapMode = () => {
    const v = viewerRef.current?.cesiumElement
    if (!v) return
    const cartographic = v.camera.positionCartographic
    if (mapMode === '3D') {
      setMapMode('2D')
      v.scene.morphTo2D(0.9)
      window.setTimeout(() => {
        v.camera.setView({
          destination: Cartesian3.fromRadians(
            cartographic.longitude,
            cartographic.latitude,
            Math.max(cartographic.height, ENTITY_FOCUS_CAMERA_HEIGHT),
          ),
        })
      }, 950)
    } else {
      setMapMode('3D')
      v.scene.morphTo3D(0.9)
      window.setTimeout(() => {
        v.camera.setView({
          destination: Cartesian3.fromRadians(cartographic.longitude, cartographic.latitude, cartographic.height),
          orientation: {
            heading: v.camera.heading,
            pitch: -Math.PI / 2,
            roll: 0,
          },
        })
      }, 950)
    }
  }

  return (
    <>
      <Viewer
        ref={viewerRef}
        full
        baseLayer={baseLayer}
        animation={false}
        timeline={false}
        homeButton={false}
        sceneModePicker={false}
        baseLayerPicker={false}
        navigationHelpButton={false}
        geocoder={false}
        infoBox={false}
        selectionIndicator={false}
        fullscreenButton={false}
        style={{ width: '100%', height: '100%' }}
      >
        {/* Layer 1: 船舶位置 & 标签 */}
        <VesselLayer />
        {/* Layer 2: 港口标记 & 标签 */}
        <PortLayer />
        {/* Layer 3: 航线网络 */}
        <RouteLayer />
        {/* Layer 4: ECA 排放控制区 */}
        <ECALayer />
        {/* Layer 5: 热力图 */}
        <HeatmapLayer />
        {/* Layer 6: 告警 & 事件可视化 */}
        <AlertLayer />
      </Viewer>
      {!globeReady && (
        <div
          style={{
            position: 'absolute',
            left: '50%',
            top: 22,
            zIndex: 12,
            transform: 'translateX(-50%)',
            padding: '7px 12px',
            borderRadius: 8,
            border: '1px solid rgba(125,211,252,0.22)',
            background: 'rgba(8,13,24,0.78)',
            color: '#bae6fd',
            fontSize: 12,
            letterSpacing: 0,
            backdropFilter: 'blur(14px)',
            pointerEvents: 'none',
          }}
        >
          正在加载本地地球底图
        </div>
      )}
      <div
        style={{
          position: 'absolute',
          left: 20,
          top: 82,
          zIndex: 11,
          display: 'flex',
          gap: 6,
          alignItems: 'center',
          padding: 8,
          borderRadius: 8,
          border: '1px solid rgba(148,163,184,0.18)',
          background: 'rgba(8,13,24,0.72)',
          backdropFilter: 'blur(14px)',
        }}
      >
        <button style={toggleButtonStyle(showRoutes)} onClick={toggleRoutes}>航线</button>
        <button style={toggleButtonStyle(showPorts)} onClick={togglePorts}>港口</button>
        <button style={toggleButtonStyle(showVessels)} onClick={toggleVessels}>船舶</button>
        <button style={toggleButtonStyle(showECA)} onClick={toggleECA}>ECA</button>
        <button style={toggleButtonStyle(showHeatmap)} onClick={toggleHeatmap}>热力</button>
        <button style={toggleButtonStyle(false)} onClick={resetCamera}>复位</button>
      </div>
      <div
        onMouseEnter={() => setSearchOpen(true)}
        onMouseLeave={() => {
          if (!searchFocused) setSearchOpen(false)
        }}
        style={{
          position: 'absolute',
          left: '50%',
          top: searchOpen || searchFocused ? 12 : -34,
          zIndex: 14,
          width: 360,
          transform: 'translateX(-50%)',
          transition: 'top 0.22s ease',
        }}
      >
        <div
          style={{
            position: 'relative',
            borderRadius: 9,
            border: '1px solid rgba(125,211,252,0.24)',
            background: 'rgba(8,13,24,0.9)',
            boxShadow: '0 18px 44px rgba(0,0,0,0.34)',
            backdropFilter: 'blur(14px)',
            overflow: 'visible',
          }}
        >
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: '28px 1fr',
              alignItems: 'center',
              height: 42,
              padding: '0 12px',
              borderBottom: searchQuery.trim() && searchResults.length > 0
                ? '1px solid rgba(255,255,255,0.08)'
                : '1px solid transparent',
            }}
          >
            <span style={{ color: '#7dd3fc', fontSize: 18, lineHeight: 1 }}>⌕</span>
            <input
              value={searchQuery}
              onFocus={() => {
                setSearchFocused(true)
                setSearchOpen(true)
              }}
              onBlur={() => {
                setSearchFocused(false)
                window.setTimeout(() => setSearchOpen(false), 120)
              }}
              onChange={(event) => setSearchQuery(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && searchResults[0]) focusSearchResult(searchResults[0])
                if (event.key === 'Escape') {
                  setSearchFocused(false)
                  setSearchOpen(false)
                }
              }}
              placeholder="搜索港口 / 航线 / 船舶"
              style={{
                width: '100%',
                height: 40,
                boxSizing: 'border-box',
                border: 'none',
                outline: 'none',
                background: 'transparent',
                color: '#e2f7ff',
                padding: 0,
                fontSize: 13,
              }}
            />
          </div>
          {(searchOpen || searchFocused) && (
            <div style={{ maxHeight: 270, overflowY: 'auto', padding: searchResults.length ? 6 : 10 }}>
              {searchQuery.trim() && searchResults.length === 0 && (
                <div style={{ color: '#78909c', fontSize: 12 }}>没有匹配结果</div>
              )}
              {searchResults.map((result) => (
                <button
                  key={result.key}
                  onMouseDown={(event) => event.preventDefault()}
                  onClick={() => focusSearchResult(result)}
                  style={{
                    width: '100%',
                    minHeight: 44,
                    display: 'grid',
                    gridTemplateColumns: '42px 1fr',
                    gap: 8,
                    alignItems: 'center',
                    border: 'none',
                    borderRadius: 6,
                    background: 'transparent',
                    color: '#dff8ff',
                    cursor: 'pointer',
                    textAlign: 'left',
                    padding: '7px 8px',
                  }}
                >
                  <span style={{ color: '#7dd3fc', fontSize: 11 }}>{result.type}</span>
                  <span style={{ display: 'grid', gap: 3, minWidth: 0 }}>
                    <span style={{ fontSize: 12, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {result.title}
                    </span>
                    <span style={{ color: '#8fa8b5', fontSize: 11, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {result.subtitle}
                    </span>
                  </span>
                </button>
              ))}
            </div>
          )}
          <div
            style={{
              position: 'absolute',
              left: '50%',
              bottom: -8,
              width: 70,
              height: 8,
              transform: 'translateX(-50%)',
              borderRadius: '0 0 8px 8px',
              background: 'rgba(14,165,233,0.58)',
              boxShadow: '0 0 12px rgba(56,189,248,0.35)',
              pointerEvents: 'none',
            }}
          />
        </div>
      </div>
      <div
        style={{
          position: 'absolute',
          left: 22,
          bottom: 112,
          zIndex: 12,
          width: 48,
          height: 208,
          display: 'grid',
          gridTemplateRows: '28px 14px 1fr 14px',
          justifyItems: 'center',
          alignItems: 'center',
          gap: 7,
          padding: '9px 8px',
          borderRadius: 8,
          border: '1px solid rgba(148,163,184,0.18)',
          background: 'rgba(8,13,24,0.72)',
          color: '#cbd5e1',
          backdropFilter: 'blur(14px)',
        }}
      >
        <button
          onClick={toggleMapMode}
          title={mapMode === '3D' ? '切换到2D地图' : '切换到3D地球'}
          style={{
            width: 26,
            height: 24,
            borderRadius: 6,
            border: '1px solid rgba(125,211,252,0.48)',
            background: 'rgba(14,165,233,0.18)',
            color: '#e0f2fe',
            fontSize: 10,
            cursor: 'pointer',
          }}
        >
          {mapMode}
        </button>
        <span style={{ fontSize: 12, color: '#7dd3fc', lineHeight: 1 }}>+</span>
        <div
          style={{
            width: 28,
            height: 122,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
          }}
        >
          <input
            type="range"
            min={0}
            max={100}
            value={zoomValue}
            onChange={(event) => setCameraHeight(Number(event.target.value))}
            title="缩放"
            style={{
              width: 24,
              height: 118,
              writingMode: 'vertical-lr',
              direction: 'rtl',
              accentColor: '#38bdf8',
              cursor: 'pointer',
            }}
          />
        </div>
        <span style={{ fontSize: 12, color: '#94a3b8', lineHeight: 1 }}>-</span>
      </div>
      <div
        style={{
          position: 'absolute',
          left: 20,
          top: 136,
          zIndex: 11,
          display: 'grid',
          gridTemplateColumns: 'repeat(3, auto)',
          gap: 8,
          padding: '7px 10px',
          borderRadius: 8,
          border: '1px solid rgba(148,163,184,0.18)',
          background: 'rgba(8,13,24,0.72)',
          color: '#cbd5e1',
          fontSize: 11,
          backdropFilter: 'blur(14px)',
        }}
      >
        <span>港口 {ports.length}</span>
        <span>航线 {routes.length}</span>
        <span>船舶 {vessels.length}</span>
        <span>实体 {cesiumEntityCount}</span>
        <span>
          {lastDataRefreshAt ? new Date(lastDataRefreshAt).toLocaleTimeString('zh-CN', { hour12: false }) : '等待数据'}
        </span>
        <span style={{ color: lastDataError ? '#fca5a5' : '#86efac' }}>
          {lastDataError ? '数据异常' : '数据正常'}
        </span>
        <span>底图 {imageryQuality}</span>
      </div>
      {lastDataError && (
        <div
          style={{
            position: 'absolute',
            left: 86,
            bottom: 24,
            zIndex: 13,
            maxWidth: 430,
            padding: '8px 10px',
            borderRadius: 8,
            border: '1px solid rgba(248,113,113,0.28)',
            background: 'rgba(69,10,10,0.72)',
            color: '#fecaca',
            fontSize: 11,
            lineHeight: 1.4,
            backdropFilter: 'blur(14px)',
          }}
        >
          实体数据刷新失败: {lastDataError}
        </div>
      )}
      {hoverInfo && (
        <div
          style={{
            position: 'absolute',
            left: Math.min(hoverInfo.x, window.innerWidth - 260),
            top: Math.min(hoverInfo.y, window.innerHeight - 116),
            zIndex: 16,
            width: 230,
            padding: '9px 10px',
            borderRadius: 8,
            border: '1px solid rgba(125,211,252,0.24)',
            background: 'rgba(5,13,22,0.88)',
            boxShadow: '0 14px 34px rgba(0,0,0,0.34)',
            color: '#dff8ff',
            pointerEvents: 'none',
            backdropFilter: 'blur(16px)',
          }}
        >
          <div style={{ color: '#7dd3fc', fontSize: 11, marginBottom: 4 }}>{hoverInfo.type}</div>
          <div style={{ fontSize: 13, fontWeight: 750, marginBottom: 5 }}>{hoverInfo.title}</div>
          <div style={{ color: '#9fb6c2', fontSize: 11, lineHeight: 1.45 }}>{hoverInfo.detail}</div>
        </div>
      )}
    </>
  )
}
