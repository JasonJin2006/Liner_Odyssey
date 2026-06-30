import { useEffect, useRef } from 'react'
import { useAlertStore } from '../../../stores/alertStore'
import { useCesiumStore } from '../../../stores/cesiumStore'
import { Color, Cartesian3 } from 'cesium'
import type { Entity } from 'cesium'

/**
 * AlertLayer 将告警以闪烁标记展示在地图上。
 * 报警位置需要从 alert 消息中解析 vessel/port 坐标；
 * 这里是占位实现——Phase 3 会连接后端实时告警事件和坐标。
 */
export default function AlertLayer() {
  const { viewer } = useCesiumStore()
  const alerts = useAlertStore((s) => s.alerts)
  const alertSphereRef = useRef<Entity | null>(null)

  // 当有新的 error 告警时，在地图中心附近闪现一个红色标记
  const hasError = alerts.some((a) => a.type === 'error')

  useEffect(() => {
    if (!viewer) return
    const entities = viewer.entities

    if (alertSphereRef.current) {
      entities.remove(alertSphereRef.current)
      alertSphereRef.current = null
    }

    if (hasError) {
      const entity = entities.add({
        id: 'alert-flash',
        position: Cartesian3.fromDegrees(-70, 20, 0),
        point: {
          pixelSize: 14,
          color: Color.RED,
          outlineColor: Color.YELLOW,
          outlineWidth: 2,
        },
      })
      alertSphereRef.current = entity
    }
  }, [hasError, viewer])

  return null
}
