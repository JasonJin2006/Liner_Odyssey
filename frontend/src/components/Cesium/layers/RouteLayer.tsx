import { useEffect } from 'react'
import { useCesiumStore } from '../../../stores/cesiumStore'
import { Color, Cartesian3, PolylineGlowMaterialProperty } from 'cesium'

export default function RouteLayer() {
  const { viewer, routes, showRoutes } = useCesiumStore()

  useEffect(() => {
    if (!viewer) return

    // 清除旧路线
    const toRemove: any[] = []
    viewer.entities.values.forEach((entity: any) => {
      if (entity.id?.startsWith('route-')) {
        toRemove.push(entity)
      }
    })
    toRemove.forEach((e) => viewer.entities.remove(e))

    if (!showRoutes) return

    for (const route of routes) {
      if (!Array.isArray(route.waypoints) || route.waypoints.length < 2) continue

      const positions = route.waypoints.map(([lng, lat]) =>
        Cartesian3.fromDegrees(lng, lat, 0),
      )

      viewer.entities.add({
        id: `route-${route.id}`,
        polyline: {
          positions,
          width: 2,
          material: new PolylineGlowMaterialProperty({
            color: route.active
              ? Color.fromCssColorString('#4488ff')
              : Color.fromCssColorString('#334466'),
            glowPower: 0.3,
          }),
        },
      })
    }
  }, [routes, showRoutes, viewer])

  return null
}
