import { useRef, useEffect } from 'react'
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
  const {
    setViewer,
    setReady,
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
  } = useCesiumStore()
  const { status, simTime } = useSimulationStore()

  useEffect(() => {
    const v = viewerRef.current?.cesiumElement
    if (v) {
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
        destination: Cartesian3.fromDegrees(150, 15, 30000000),
        orientation: {
          heading: 0,
          pitch: -Math.PI / 2,
          roll: 0,
        },
      })
    }
  }, [])

  useEffect(() => {
    const v = viewerRef.current?.cesiumElement
    if (!v) return
    const start = JulianDate.fromDate(SIM_START_DATE)
    v.clock.currentTime = JulianDate.addHours(start, simTime.hours, new JulianDate())
    v.clock.multiplier = Math.max(1, simTime.speed) * 3600
    v.clock.shouldAnimate = status === 'running'
  }, [simTime.hours, simTime.speed, status])

  const resetCamera = () => {
    const v = viewerRef.current?.cesiumElement
    if (!v) return
    v.camera.flyTo({
      destination: Cartesian3.fromDegrees(150, 15, 30000000),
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
          bottom: 42,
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
    </>
  )
}
