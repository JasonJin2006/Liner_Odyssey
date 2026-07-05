import { useRef, useEffect, useState } from 'react'
import { Viewer, type CesiumComponentRef } from 'resium'
import {
  type Viewer as CesiumViewer,
  Cartesian3,
  ClockRange,
  ClockStep,
  JulianDate,
} from 'cesium'
import { useCesiumStore } from '../../stores/cesiumStore'
import { useSimulationStore } from '../../stores/simulationStore'
import { useGlobalStore } from '../../stores/globalStore'
import VesselLayer from './layers/VesselLayer'
import PortLayer from './layers/PortLayer'
import RouteLayer from './layers/RouteLayer'
import ECALayer from './layers/ECALayer'
import HeatmapLayer from './layers/HeatmapLayer'
import AlertLayer from './layers/AlertLayer'

const SIM_START_DATE = new Date(Date.UTC(2026, 0, 1, 0, 0, 0))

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

export default function CesiumView() {
  const viewerRef = useRef<CesiumComponentRef<CesiumViewer>>(null)
  const hasFocusedDataRef = useRef(false)
  const hasInitializedViewerRef = useRef(false)
  const {
    setViewer,
    setReady,
    ports,
    routes,
    vessels,
    showVesselLabels,
    showPortLabels,
    showRoutes,
    showECA,
    showHeatmap,
    toggleVesselLabels,
    togglePortLabels,
    toggleRoutes,
    toggleECA,
    toggleHeatmap,
    lastDataRefreshAt,
    lastDataError,
  } = useCesiumStore()
  const { status, simTime } = useSimulationStore()
  const rightPanelOpen = useGlobalStore((s) => s.rightPanelOpen)
  const [cesiumEntityCount, setCesiumEntityCount] = useState(0)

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
    if (!v) return
    const start = JulianDate.fromDate(SIM_START_DATE)
    v.clock.currentTime = JulianDate.addHours(start, simTime.hours, new JulianDate())
    v.clock.multiplier = Math.max(1, simTime.speed) * 3600
    v.clock.shouldAnimate = status === 'running'
  }, [simTime.hours, simTime.speed, status])

  useEffect(() => {
    const id = window.setInterval(() => {
      const v = viewerRef.current?.cesiumElement
      if (v) setCesiumEntityCount(v.entities.values.length)
    }, 1000)
    return () => window.clearInterval(id)
  }, [])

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

  return (
    <>
      <Viewer
        ref={viewerRef}
        full
        animation
        timeline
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
        <button style={toggleButtonStyle(showPortLabels)} onClick={togglePortLabels}>港名</button>
        <button style={toggleButtonStyle(showVesselLabels)} onClick={toggleVesselLabels}>船名</button>
        <button style={toggleButtonStyle(showECA)} onClick={toggleECA}>ECA</button>
        <button style={toggleButtonStyle(showHeatmap)} onClick={toggleHeatmap}>热力</button>
        <button style={toggleButtonStyle(false)} onClick={resetCamera}>复位</button>
      </div>
      <div
        style={{
          position: 'absolute',
          right: rightPanelOpen ? 416 : 20,
          top: 20,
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
      </div>
      {lastDataError && (
        <div
          style={{
            position: 'absolute',
            right: rightPanelOpen ? 416 : 20,
            top: 58,
            zIndex: 11,
            maxWidth: 360,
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
    </>
  )
}
