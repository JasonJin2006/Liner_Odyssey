import { useEffect, useRef, useState } from 'react'
import { useCesiumStore } from '../../../stores/cesiumStore'
import { usePortStore } from '../../../stores/portStore'
import { useVesselStore } from '../../../stores/vesselStore'
import { useGlobalStore } from '../../../stores/globalStore'
import {
  Cartesian3,
  Color,
  VerticalOrigin,
  HorizontalOrigin,
  LabelStyle,
  ScreenSpaceEventHandler,
  ScreenSpaceEventType,
  NearFarScalar,
  Cartesian2,
  HeightReference,
  PolylineDashMaterialProperty,
} from 'cesium'
import type { Entity, Viewer as CesiumViewer } from 'cesium'

const MARKER_HEIGHT = 0
const ROUTE_PLANE_HEIGHT = 0
const MARKER_NEAR_DEPTH_TEST_DISTANCE = Number.POSITIVE_INFINITY
const PORT_FOCUS_HEIGHT = 25_000
const FRONT_SIDE_DOT_THRESHOLD = -0.05

/** 根据泊位数决定色点大小 */
function getPointSize(totalBerths: number): number {
  if (totalBerths >= 15) return 12
  if (totalBerths >= 8) return 10
  if (totalBerths >= 4) return 8
  return 7
}

function focusOnLocation(viewer: CesiumViewer, longitude: number, latitude: number) {
  viewer.camera.flyTo({
    destination: Cartesian3.fromDegrees(longitude, latitude, PORT_FOCUS_HEIGHT),
    orientation: {
      heading: viewer.camera.heading,
      pitch: -Math.PI / 2,
      roll: 0,
    },
    duration: 0.9,
  })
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

export default function PortLayer() {
  const { viewer, ready, showPorts, showPortLabels, selectedEntity, selectEntity } = useCesiumStore()
  const ports = useCesiumStore((s) => s.ports)
  const portDetails = usePortStore((s) => s.ports)
  const selectPort = usePortStore((s) => s.selectPort)
  const inspectPort = usePortStore((s) => s.inspectPort)
  const inspectVessel = useVesselStore((s) => s.inspectVessel)
  const setActiveRightTab = useGlobalStore((s) => s.setActiveRightTab)
  const setRightPanelOpen = useGlobalStore((s) => s.setRightPanelOpen)
  const entityRefs = useRef<Map<string, Entity>>(new Map())
  const cameraFrameRef = useRef<number | null>(null)
  const [cameraVersion, setCameraVersion] = useState(0)

  useEffect(() => {
    if (!viewerUsable(viewer)) return
    const scheduleRefresh = () => {
      if (cameraFrameRef.current !== null) return
      cameraFrameRef.current = window.requestAnimationFrame(() => {
        cameraFrameRef.current = null
        setCameraVersion((version) => version + 1)
      })
    }
    const removeChanged = viewer.camera.changed.addEventListener(scheduleRefresh)
    viewer.camera.moveEnd.addEventListener(scheduleRefresh)
    scheduleRefresh()
    return () => {
      removeChanged()
      if (viewerUsable(viewer)) viewer.camera.moveEnd.removeEventListener(scheduleRefresh)
      if (cameraFrameRef.current !== null) window.cancelAnimationFrame(cameraFrameRef.current)
    }
  }, [viewer])

  // 核心渲染
  useEffect(() => {
    if (!viewerUsable(viewer) || !ready) return

    const entities = viewer.entities
    if (!showPorts) {
      for (const entity of entityRefs.current.values()) entities.remove(entity)
      entityRefs.current.clear()
      return
    }
    if (ports.length === 0) return

    // 清理废弃实体
    const currentIds = new Set(ports.map((p) => p.id))
    for (const [id, entity] of entityRefs.current) {
      if (!currentIds.has(id)) {
        entities.remove(entity)
        entityRefs.current.delete(id)
      }
    }

    // 创建/更新港口实体
    for (const p of ports) {
      const existing = entityRefs.current.get(p.id)
      const pos = Cartesian3.fromDegrees(p.longitude, p.latitude, MARKER_HEIGHT)
      const frontSide = isFrontSide(viewer, pos)
      const tetherPositions = [
        Cartesian3.fromDegrees(p.longitude, p.latitude, MARKER_HEIGHT),
        Cartesian3.fromDegrees(p.longitude, p.latitude, ROUTE_PLANE_HEIGHT),
      ]
      const selected = selectedEntity?.type === 'port' && selectedEntity.id === p.id
      const congestionColor = p.congestion >= 1.5
        ? '#ef4444'
        : p.congestion >= 1.2
          ? '#f59e0b'
          : '#22d3ee'
      const pointSize = selected ? getPointSize(p.vesselsAtBerth) + 3 : getPointSize(p.vesselsAtBerth)
      const pointColor = Color.fromCssColorString(congestionColor).withAlpha(selected ? 0.98 : 0.86)
      const outlineColor = Color.fromCssColorString(selected ? '#fef08a' : '#e5f6ff').withAlpha(selected ? 1 : 0.88)
      const tetherColor = Color.fromCssColorString(selected ? '#fef08a' : '#7dd3fc').withAlpha(selected ? 0.72 : 0.32)

      if (existing) {
        existing.show = frontSide
        ;(existing.position as any).setValue(pos)
        if (existing.polyline) {
          ;(existing.polyline as any).positions = tetherPositions
          ;(existing.polyline as any).width = selected ? 1.8 : 1
          ;(existing.polyline as any).material = new PolylineDashMaterialProperty({
            color: tetherColor,
            dashLength: selected ? 10 : 8,
          })
        }
        if (existing.point) {
          ;(existing.point as any).pixelSize = pointSize
          ;(existing.point as any).color = pointColor
          ;(existing.point as any).outlineColor = outlineColor
          ;(existing.point as any).outlineWidth = selected ? 2 : 1
          ;(existing.point as any).heightReference = HeightReference.NONE
          ;(existing.point as any).disableDepthTestDistance = MARKER_NEAR_DEPTH_TEST_DISTANCE
        }
        if (existing.label) {
          ;(existing.label as any).text = showPortLabels ? p.name : ''
          ;(existing.label as any).font = selected ? '12px "Microsoft YaHei", sans-serif' : '10px "Microsoft YaHei", sans-serif'
          ;(existing.label as any).heightReference = HeightReference.NONE
          ;(existing.label as any).disableDepthTestDistance = MARKER_NEAR_DEPTH_TEST_DISTANCE
        }
      } else {
        const entity = entities.add({
          id: `port-${p.id}`,
          show: frontSide,
          position: pos,
          polyline: {
            positions: tetherPositions,
            width: selected ? 1.8 : 1,
            material: new PolylineDashMaterialProperty({
              color: tetherColor,
              dashLength: selected ? 10 : 8,
            }),
          },
          point: {
            pixelSize: pointSize,
            color: pointColor,
            outlineColor,
            outlineWidth: selected ? 2 : 1,
            heightReference: HeightReference.NONE,
            disableDepthTestDistance: MARKER_NEAR_DEPTH_TEST_DISTANCE,
            scaleByDistance: new NearFarScalar(4.0e6, 1.0, 2.2e7, 0.42),
          },
          label: {
            text: showPortLabels ? p.name : '',
            font: selected ? '12px "Microsoft YaHei", sans-serif' : '10px "Microsoft YaHei", sans-serif',
            fillColor: Color.fromCssColorString('#ffffff'),
            outlineColor: Color.fromCssColorString('#03121f'),
            outlineWidth: 3,
            style: LabelStyle.FILL_AND_OUTLINE,
            verticalOrigin: VerticalOrigin.BOTTOM,
            horizontalOrigin: HorizontalOrigin.CENTER,
            heightReference: HeightReference.NONE,
            disableDepthTestDistance: MARKER_NEAR_DEPTH_TEST_DISTANCE,
            pixelOffset: new Cartesian2(0, -14),
            backgroundColor: Color.fromCssColorString('#04111d').withAlpha(0.56),
            showBackground: true,
            backgroundPadding: new Cartesian2(5, 3),
            scaleByDistance: new NearFarScalar(4.0e6, 1.0, 2.2e7, 0.28),
          },
        })

        entityRefs.current.set(p.id, entity)
      }
    }
  }, [ports, viewer, ready, showPorts, showPortLabels, selectedEntity, cameraVersion])

  // 点击拾取
  useEffect(() => {
    if (!viewerUsable(viewer) || !ready) return
    const handler = new ScreenSpaceEventHandler(viewer.scene.canvas)
    handler.setInputAction((click: any) => {
      const picked = viewer.scene.pick(click.position)
      if (picked && picked.id && typeof picked.id.id === 'string' && picked.id.id.startsWith('port-')) {
        const id = picked.id.id.replace('port-', '')
        const port = portDetails.find((p) => p.id === id) ?? null
        const cesiumPort = ports.find((p) => p.id === id)
        selectPort(id)
        inspectPort(port)
        inspectVessel(null)
        const longitude = port?.position.longitude ?? cesiumPort?.longitude
        const latitude = port?.position.latitude ?? cesiumPort?.latitude
        selectEntity({
          type: 'port',
          id,
          title: port?.name ?? cesiumPort?.name ?? id,
          data: {
            region: port?.region ?? cesiumPort?.region,
            congestion: port?.congestion ?? cesiumPort?.congestion,
            berthUtilization: port?.berthUtilization,
            waitingVessels: port?.waitingVessels,
            longitude,
            latitude,
          },
        })
        if (typeof longitude === 'number' && typeof latitude === 'number') {
          focusOnLocation(viewer, longitude, latitude)
        }
        setActiveRightTab('details')
        setRightPanelOpen(true)
      }
    }, ScreenSpaceEventType.LEFT_CLICK)
    return () => handler.destroy()
  }, [
    viewer,
    ready,
    ports,
    portDetails,
    selectPort,
    inspectPort,
    inspectVessel,
    selectEntity,
    setActiveRightTab,
    setRightPanelOpen,
  ])

  return null
}
