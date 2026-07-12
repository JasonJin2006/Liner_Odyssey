import { useCesiumStore } from '../../../stores/cesiumStore'
import { useVesselStore } from '../../../stores/vesselStore'
import { usePortStore } from '../../../stores/portStore'
import { useGlobalStore } from '../../../stores/globalStore'
import {
  Cartesian3,
  Color,
  VerticalOrigin,
  HorizontalOrigin,
  LabelStyle,
  ScreenSpaceEventHandler,
  ScreenSpaceEventType,
  Cartesian2,
  Cartographic,
  HeightReference,
  PolylineDashMaterialProperty,
  Rectangle,
} from 'cesium'
import { useEffect, useRef, useState } from 'react'
import type { Entity, Viewer as CesiumViewer } from 'cesium'

const MARKER_HEIGHT = 0
const ROUTE_PLANE_HEIGHT = 0
const MARKER_NEAR_DEPTH_TEST_DISTANCE = Number.POSITIVE_INFINITY
const VESSEL_FOCUS_HEIGHT = 25_000
const DENSE_AIS_ENTITY_THRESHOLD = 80
const VIEW_RECTANGLE_MARGIN_RADIANS = 0.08
const FRONT_SIDE_DOT_THRESHOLD = -0.05

function focusOnLocation(viewer: CesiumViewer, longitude: number, latitude: number) {
  viewer.camera.flyTo({
    destination: Cartesian3.fromDegrees(longitude, latitude, VESSEL_FOCUS_HEIGHT),
    orientation: {
      heading: viewer.camera.heading,
      pitch: -Math.PI / 2,
      roll: 0,
    },
    duration: 0.9,
  })
}

function expandRectangle(rectangle: Rectangle) {
  return Rectangle.fromRadians(
    rectangle.west - VIEW_RECTANGLE_MARGIN_RADIANS,
    Math.max(-Math.PI / 2, rectangle.south - VIEW_RECTANGLE_MARGIN_RADIANS),
    rectangle.east + VIEW_RECTANGLE_MARGIN_RADIANS,
    Math.min(Math.PI / 2, rectangle.north + VIEW_RECTANGLE_MARGIN_RADIANS),
  )
}

function viewerUsable(viewer: CesiumViewer | null | undefined) {
  try {
    return !!viewer && !viewer.isDestroyed?.() && !!viewer.scene && !!viewer.camera && !!viewer.entities
  } catch {
    return false
  }
}

function isFrontSide(viewer: CesiumViewer, position: Cartesian3) {
  const pointNormal = Cartesian3.normalize(position, new Cartesian3())
  const cameraNormal = Cartesian3.normalize(viewer.camera.positionWC, new Cartesian3())
  return Cartesian3.dot(pointNormal, cameraNormal) > FRONT_SIDE_DOT_THRESHOLD
}

export default function VesselLayer() {
  const { viewer, showVessels, showVesselLabels, selectedEntity, selectEntity, setCameraTrackId } = useCesiumStore()
  const vessels = useVesselStore((s) => s.vessels)
  const selectVessel = useVesselStore((s) => s.selectVessel)
  const inspectVessel = useVesselStore((s) => s.inspectVessel)
  const inspectPort = usePortStore((s) => s.inspectPort)
  const setActiveRightTab = useGlobalStore((s) => s.setActiveRightTab)
  const setRightPanelOpen = useGlobalStore((s) => s.setRightPanelOpen)
  const entityRefs = useRef<Map<string, Entity>>(new Map())
  const cameraFrameRef = useRef<number | null>(null)
  const [cameraVersion, setCameraVersion] = useState(0)

  useEffect(() => {
    if (!viewerUsable(viewer)) return
    const scheduleCullRefresh = () => {
      if (cameraFrameRef.current !== null) return
      cameraFrameRef.current = window.requestAnimationFrame(() => {
        cameraFrameRef.current = null
        setCameraVersion((version) => version + 1)
      })
    }
    const removeChanged = viewer.camera.changed.addEventListener(scheduleCullRefresh)
    viewer.camera.moveEnd.addEventListener(scheduleCullRefresh)
    scheduleCullRefresh()
    return () => {
      removeChanged()
      if (viewerUsable(viewer)) viewer.camera.moveEnd.removeEventListener(scheduleCullRefresh)
      if (cameraFrameRef.current !== null) window.cancelAnimationFrame(cameraFrameRef.current)
    }
  }, [viewer])

  // 同步 cesium
  useEffect(() => {
    if (!viewerUsable(viewer)) return
    if (!showVessels) {
      for (const entity of entityRefs.current.values()) viewer.entities.remove(entity)
      entityRefs.current.clear()
      return
    }
    const entities = viewer.entities
    const denseAisMode = vessels.length > DENSE_AIS_ENTITY_THRESHOLD
    const viewRectangle = denseAisMode
      ? viewer.camera.computeViewRectangle(viewer.scene.globe.ellipsoid)
      : undefined
    const expandedViewRectangle = viewRectangle ? expandRectangle(viewRectangle) : undefined
    const selectedId = selectedEntity?.type === 'vessel' ? selectedEntity.id : null
    const visibleVessels = denseAisMode && expandedViewRectangle
      ? vessels.filter((v) => {
        if (v.id === selectedId) return true
        const isAisVessel = v.type === 'AIS' || v.id.startsWith('ais-')
        if (!isAisVessel) return true
        return Rectangle.contains(
          expandedViewRectangle,
          Cartographic.fromDegrees(v.position.longitude, v.position.latitude),
        )
      })
      : vessels

    // 清理已移除的 vessel
    const currentIds = new Set(visibleVessels.map((v) => v.id))
    for (const [id, entity] of entityRefs.current) {
      if (!currentIds.has(id)) {
        entities.remove(entity)
        entityRefs.current.delete(id)
      }
    }

    // 新增 / 更新
    for (const v of visibleVessels) {
      const existing = entityRefs.current.get(v.id)
      const pos = Cartesian3.fromDegrees(v.position.longitude, v.position.latitude, MARKER_HEIGHT)
      const frontSide = isFrontSide(viewer, pos)
      const tetherPositions = [
        Cartesian3.fromDegrees(v.position.longitude, v.position.latitude, MARKER_HEIGHT),
        Cartesian3.fromDegrees(v.position.longitude, v.position.latitude, ROUTE_PLANE_HEIGHT),
      ]
      const selected = selectedEntity?.type === 'vessel' && selectedEntity.id === v.id
      const isAisVessel = v.type === 'AIS' || v.id.startsWith('ais-')
      const showDetailAdornment = selected || !(denseAisMode && isAisVessel)
      const labelText = showVesselLabels && showDetailAdornment ? v.name : ''
      const atSea = v.status === 'at_sea' || v.status === 'at sea'
      const color = selected
        ? Color.fromCssColorString('#facc15')
        : atSea
          ? Color.fromCssColorString('#44ff88')
          : Color.fromCssColorString('#60a5fa')
      const pointColor = color.withAlpha(selected ? 0.98 : 0.84)
      const outlineColor = Color.fromCssColorString(selected ? '#fef08a' : '#e5f6ff').withAlpha(selected ? 1 : 0.78)
      const tetherColor = Color.fromCssColorString(selected ? '#fef08a' : '#44ff88').withAlpha(selected ? 0.72 : 0.34)

      if (existing) {
        existing.show = frontSide
        ;(existing.position as any).setValue(pos)
        if (existing.polyline) {
          ;(existing.polyline as any).positions = tetherPositions
          ;(existing.polyline as any).show = showDetailAdornment
          ;(existing.polyline as any).width = selected ? 1.8 : 1
          ;(existing.polyline as any).material = new PolylineDashMaterialProperty({
            color: tetherColor,
            dashLength: selected ? 10 : 8,
          })
        }
        if (existing.point) {
          ;(existing.point as any).pixelSize = selected ? 12 : denseAisMode && isAisVessel ? 5 : 8
          ;(existing.point as any).color = pointColor
          ;(existing.point as any).outlineColor = outlineColor
          ;(existing.point as any).outlineWidth = selected ? 2 : 1
          ;(existing.point as any).heightReference = HeightReference.NONE
          ;(existing.point as any).disableDepthTestDistance = MARKER_NEAR_DEPTH_TEST_DISTANCE
        }
        if (existing.label) {
          ;(existing.label as any).text = labelText
          ;(existing.label as any).font = selected ? '12px sans-serif' : '10px sans-serif'
          ;(existing.label as any).heightReference = HeightReference.NONE
          ;(existing.label as any).disableDepthTestDistance = MARKER_NEAR_DEPTH_TEST_DISTANCE
        }
      } else {
        const entity = entities.add({
          id: `vessel-${v.id}`,
          show: frontSide,
          position: pos,
          polyline: {
            positions: tetherPositions,
            show: showDetailAdornment,
            width: selected ? 1.8 : 1,
            material: new PolylineDashMaterialProperty({
              color: tetherColor,
              dashLength: selected ? 10 : 8,
            }),
          },
          point: {
            pixelSize: selected ? 12 : denseAisMode && isAisVessel ? 5 : 8,
            color: pointColor,
            outlineColor,
            outlineWidth: selected ? 2 : 1,
            heightReference: HeightReference.NONE,
            disableDepthTestDistance: MARKER_NEAR_DEPTH_TEST_DISTANCE,
          },
          label: {
            text: labelText,
            font: selected ? '12px sans-serif' : '10px sans-serif',
            fillColor: Color.fromCssColorString('#ffffff'),
            outlineColor: Color.fromCssColorString('#03121f'),
            outlineWidth: 3,
            style: LabelStyle.FILL_AND_OUTLINE,
            verticalOrigin: VerticalOrigin.BOTTOM,
            horizontalOrigin: HorizontalOrigin.CENTER,
            heightReference: HeightReference.NONE,
            disableDepthTestDistance: MARKER_NEAR_DEPTH_TEST_DISTANCE,
            pixelOffset: new Cartesian2(0, -10),
            backgroundColor: Color.fromCssColorString('#04111d').withAlpha(0.52),
            showBackground: true,
            backgroundPadding: new Cartesian2(5, 3),
          },
        })
        entityRefs.current.set(v.id, entity)
      }
    }
  }, [vessels, viewer, showVessels, showVesselLabels, selectedEntity, cameraVersion])

  // 点击拾取
  useEffect(() => {
    if (!viewerUsable(viewer)) return
    const handler = new ScreenSpaceEventHandler(viewer.scene.canvas)
    handler.setInputAction((click: any) => {
      const picked = viewer.scene.pick(click.position)
      if (picked && picked.id && typeof picked.id.id === 'string' && picked.id.id.startsWith('vessel-')) {
        const id = picked.id.id.replace('vessel-', '')
        const vessel = vessels.find((v) => v.id === id) ?? null
        selectVessel(id)
        inspectVessel(vessel)
        inspectPort(null)
        if (vessel) {
          selectEntity({
            type: 'vessel',
            id,
            title: vessel.name,
            data: {
              status: vessel.status,
              speed: vessel.speed,
              heading: vessel.position.heading,
              longitude: vessel.position.longitude,
              latitude: vessel.position.latitude,
              voyage: vessel.voyage,
              capacity: vessel.capacity,
            },
          })
        }
        setCameraTrackId(id)
        if (vessel) {
          focusOnLocation(viewer, vessel.position.longitude, vessel.position.latitude)
        }
        setActiveRightTab('details')
        setRightPanelOpen(true)
      }
    }, ScreenSpaceEventType.LEFT_CLICK)
    return () => handler.destroy()
  }, [
    viewer,
    vessels,
    selectVessel,
    inspectVessel,
    inspectPort,
    selectEntity,
    setCameraTrackId,
    setActiveRightTab,
    setRightPanelOpen,
  ])

  return null
}
