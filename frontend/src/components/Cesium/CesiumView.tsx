import { useRef, useEffect } from 'react'
import { Viewer, type CesiumComponentRef } from 'resium'
import { type Viewer as CesiumViewer, Cartesian3 } from 'cesium'
import { useCesiumStore } from '../../stores/cesiumStore'
import VesselLayer from './layers/VesselLayer'
import PortLayer from './layers/PortLayer'
import RouteLayer from './layers/RouteLayer'
import ECALayer from './layers/ECALayer'
import HeatmapLayer from './layers/HeatmapLayer'
import AlertLayer from './layers/AlertLayer'

export default function CesiumView() {
  const viewerRef = useRef<CesiumComponentRef<CesiumViewer>>(null)
  const { setViewer, setReady } = useCesiumStore()

  useEffect(() => {
    const v = viewerRef.current?.cesiumElement
    if (v) {
      setViewer(v)
      setReady(true)
      // 飞至全球视角，俯瞰所有港口
      v.camera.setView({
        destination: Cartesian3.fromDegrees(150, 15, 30000000),
        orientation: {
          heading: 0,
          pitch: -Math.PI / 2,
          roll: 0,
        },
      })
      console.log('[CesiumView] Viewer ready, camera set to global view')
    }
  }, [])

  return (
    <Viewer
      ref={viewerRef}
      full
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
  )
}
