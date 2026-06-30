import { useEffect } from 'react'
import { useCesiumStore } from '../../../stores/cesiumStore'
import { Color, Cartesian3 } from 'cesium'

export default function ECALayer() {
  const { viewer, ecaZones, showECA } = useCesiumStore()

  useEffect(() => {
    if (!viewer) return

    // 清除旧 ECA 区域
    const toRemove: any[] = []
    viewer.entities.values.forEach((entity: any) => {
      if (entity.id?.startsWith('eca-')) {
        toRemove.push(entity)
      }
    })
    toRemove.forEach((e) => viewer.entities.remove(e))

    if (!showECA) return

    for (const zone of ecaZones) {
      const positions = zone.boundaries.map(([lng, lat]) =>
        Cartesian3.fromDegrees(lng, lat, 0),
      )

      viewer.entities.add({
        id: `eca-${zone.id}`,
        polygon: {
          hierarchy: positions,
          material: Color.fromCssColorString('rgba(255, 68, 68, 0.12)'),
          outline: true,
          outlineColor: Color.fromCssColorString('rgba(255, 68, 68, 0.35)'),
          outlineWidth: 1,
        },
      })
    }
  }, [ecaZones, showECA, viewer])

  return null
}
