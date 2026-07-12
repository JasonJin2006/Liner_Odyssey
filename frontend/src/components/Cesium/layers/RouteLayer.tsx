import { useEffect, useRef } from 'react'
import { useCesiumStore } from '../../../stores/cesiumStore'
import { useGlobalStore } from '../../../stores/globalStore'
import { usePortStore } from '../../../stores/portStore'
import { useVesselStore } from '../../../stores/vesselStore'
import {
  Cartesian2,
  Cartesian3,
  Color,
  HorizontalOrigin,
  LabelStyle,
  PolylineGlowMaterialProperty,
  ScreenSpaceEventHandler,
  ScreenSpaceEventType,
  VerticalOrigin,
  ArcType,
} from 'cesium'
import type { Entity } from 'cesium'
import type { Viewer as CesiumViewer } from 'cesium'

const SEA_SURFACE_LINE_HEIGHT = 0
const ROUTE_LABEL_HEIGHT = 0

function routeMidpoint(waypoints: [number, number][]): [number, number] {
  return waypoints[Math.floor((waypoints.length - 1) / 2)] ?? waypoints[0]
}

function viewerUsable(viewer: CesiumViewer | null | undefined) {
  try {
    return !!viewer && !viewer.isDestroyed?.() && !!viewer.scene && !!viewer.entities
  } catch {
    return false
  }
}

export default function RouteLayer() {
  const { viewer, routes, showRoutes, selectedEntity, selectEntity } = useCesiumStore()
  const setActiveRightTab = useGlobalStore((s) => s.setActiveRightTab)
  const setRightPanelOpen = useGlobalStore((s) => s.setRightPanelOpen)
  const inspectPort = usePortStore((s) => s.inspectPort)
  const inspectVessel = useVesselStore((s) => s.inspectVessel)
  const entityRefs = useRef<Map<string, Entity[]>>(new Map())

  useEffect(() => {
    if (!viewerUsable(viewer)) return

    const entities = viewer.entities
    const currentIds = new Set(showRoutes ? routes.map((route) => route.id) : [])

    for (const [id, routeEntities] of entityRefs.current) {
      if (!currentIds.has(id)) {
        routeEntities.forEach((entity) => entities.remove(entity))
        entityRefs.current.delete(id)
      }
    }

    if (!showRoutes) return

    for (const route of routes) {
      if (!Array.isArray(route.waypoints) || route.waypoints.length < 2) continue

      const existing = entityRefs.current.get(route.id)
      const selected = selectedEntity?.type === 'route' && selectedEntity.id === route.id
      const positions = route.waypoints.map(([lng, lat]) => Cartesian3.fromDegrees(lng, lat, SEA_SURFACE_LINE_HEIGHT))
      const color = selected
        ? Color.fromCssColorString('#facc15')
        : route.active
          ? Color.fromCssColorString('#38bdf8')
          : Color.fromCssColorString('#334466')
      const [labelLng, labelLat] = routeMidpoint(route.waypoints)

      if (existing) {
        const [lineEntity, labelEntity] = existing
        if (lineEntity.polyline) {
          ;(lineEntity.polyline as any).positions = positions
          ;(lineEntity.polyline as any).width = selected ? 6 : 3
          ;(lineEntity.polyline as any).clampToGround = false
          ;(lineEntity.polyline as any).material = new PolylineGlowMaterialProperty({
            color,
            glowPower: selected ? 0.36 : 0.22,
          })
        }
        if (labelEntity.position) {
          ;(labelEntity.position as any).setValue(Cartesian3.fromDegrees(labelLng, labelLat, ROUTE_LABEL_HEIGHT))
        }
        if (labelEntity.label) {
          ;(labelEntity.label as any).text = ''
          ;(labelEntity.label as any).fillColor = selected ? Color.fromCssColorString('#fef08a') : Color.WHITE
          ;(labelEntity.label as any).font = selected ? '12px sans-serif' : '10px sans-serif'
        }
        continue
      }

      const lineEntity = entities.add({
        id: `route-${route.id}`,
        polyline: {
          positions,
          width: selected ? 6 : 3,
          arcType: ArcType.GEODESIC,
          clampToGround: false,
          material: new PolylineGlowMaterialProperty({
            color,
            glowPower: selected ? 0.36 : 0.22,
          }),
        },
        properties: {
          route,
        },
      })

      const labelEntity = entities.add({
        id: `route-label-${route.id}`,
        position: Cartesian3.fromDegrees(labelLng, labelLat, ROUTE_LABEL_HEIGHT),
        label: {
          text: '',
          font: selected ? '12px sans-serif' : '10px sans-serif',
          fillColor: selected ? Color.fromCssColorString('#fef08a') : Color.WHITE,
          outlineColor: Color.fromCssColorString('#03121f'),
          outlineWidth: 3,
          style: LabelStyle.FILL_AND_OUTLINE,
          verticalOrigin: VerticalOrigin.BOTTOM,
          horizontalOrigin: HorizontalOrigin.CENTER,
          pixelOffset: new Cartesian2(0, -8),
          backgroundColor: Color.fromCssColorString('#04111d').withAlpha(0.48),
          showBackground: true,
          backgroundPadding: new Cartesian2(5, 3),
        },
      })

      entityRefs.current.set(route.id, [lineEntity, labelEntity])
    }
  }, [routes, showRoutes, viewer, selectedEntity])

  useEffect(() => {
    if (!viewerUsable(viewer)) return
    const handler = new ScreenSpaceEventHandler(viewer.scene.canvas)
    handler.setInputAction((click: any) => {
      const picked = viewer.scene.pick(click.position)
      if (!picked || !picked.id || typeof picked.id.id !== 'string') return
      const rawId = picked.id.id
      const id = rawId.startsWith('route-label-')
        ? rawId.replace('route-label-', '')
        : rawId.startsWith('route-')
          ? rawId.replace('route-', '')
          : null
      if (!id) return

      const route = routes.find((item) => item.id === id)
      if (!route) return

      inspectPort(null)
      inspectVessel(null)
      selectEntity({
        type: 'route',
        id,
        title: route.name ?? route.id,
        data: {
          fromPort: route.fromPort,
          toPort: route.toPort,
          waypoints: route.waypoints.length,
          waypointList: route.waypoints,
          active: route.active,
          vesselCount: route.vesselCount,
          utilization: route.utilization,
        },
      })
      viewer.flyTo(picked.id)
      setActiveRightTab('details')
      setRightPanelOpen(true)
    }, ScreenSpaceEventType.LEFT_CLICK)
    return () => handler.destroy()
  }, [viewer, routes, inspectPort, inspectVessel, selectEntity, setActiveRightTab, setRightPanelOpen])

  return null
}
