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
} from 'cesium'
import { useEffect, useRef } from 'react'
import type { Entity } from 'cesium'

export default function VesselLayer() {
  const { viewer, showVesselLabels, selectedEntity, selectEntity, setCameraTrackId } = useCesiumStore()
  const vessels = useVesselStore((s) => s.vessels)
  const selectVessel = useVesselStore((s) => s.selectVessel)
  const inspectVessel = useVesselStore((s) => s.inspectVessel)
  const inspectPort = usePortStore((s) => s.inspectPort)
  const setActiveRightTab = useGlobalStore((s) => s.setActiveRightTab)
  const setRightPanelOpen = useGlobalStore((s) => s.setRightPanelOpen)
  const entityRefs = useRef<Map<string, Entity>>(new Map())

  // 同步 cesium
  useEffect(() => {
    if (!viewer) return
    const entities = viewer.entities

    // 清理已移除的 vessel
    const currentIds = new Set(vessels.map((v) => v.id))
    for (const [id, entity] of entityRefs.current) {
      if (!currentIds.has(id)) {
        entities.remove(entity)
        entityRefs.current.delete(id)
      }
    }

    // 新增 / 更新
    for (const v of vessels) {
      const existing = entityRefs.current.get(v.id)
      const pos = Cartesian3.fromDegrees(v.position.longitude, v.position.latitude, 120000)
      const selected = selectedEntity?.type === 'vessel' && selectedEntity.id === v.id
      const atSea = v.status === 'at_sea' || v.status === 'at sea'
      const color = selected
        ? Color.fromCssColorString('#facc15')
        : atSea
          ? Color.fromCssColorString('#44ff88')
          : Color.fromCssColorString('#60a5fa')
      const pointColor = color.withAlpha(selected ? 0.98 : 0.84)
      const outlineColor = Color.fromCssColorString(selected ? '#fef08a' : '#e5f6ff').withAlpha(selected ? 1 : 0.78)

      if (existing) {
        ;(existing.position as any).setValue(pos)
        if (existing.point) {
          ;(existing.point as any).pixelSize = selected ? 12 : 8
          ;(existing.point as any).color = pointColor
          ;(existing.point as any).outlineColor = outlineColor
          ;(existing.point as any).outlineWidth = selected ? 2 : 1
        }
        if (existing.label) {
          ;(existing.label as any).text = showVesselLabels ? v.name : ''
          ;(existing.label as any).font = selected ? '12px sans-serif' : '10px sans-serif'
        }
      } else {
        const entity = entities.add({
          id: `vessel-${v.id}`,
          position: pos,
          point: {
            pixelSize: selected ? 12 : 8,
            color: pointColor,
            outlineColor,
            outlineWidth: selected ? 2 : 1,
          },
          label: {
            text: showVesselLabels ? v.name : '',
            font: selected ? '12px sans-serif' : '10px sans-serif',
            fillColor: Color.fromCssColorString('#ffffff'),
            outlineColor: Color.fromCssColorString('#03121f'),
            outlineWidth: 3,
            style: LabelStyle.FILL_AND_OUTLINE,
            verticalOrigin: VerticalOrigin.BOTTOM,
            horizontalOrigin: HorizontalOrigin.CENTER,
            pixelOffset: new Cartesian2(0, -10),
            backgroundColor: Color.fromCssColorString('#04111d').withAlpha(0.52),
            showBackground: true,
            backgroundPadding: new Cartesian2(5, 3),
          },
        })
        entityRefs.current.set(v.id, entity)
      }
    }
  }, [vessels, viewer, showVesselLabels, selectedEntity])

  // 点击拾取
  useEffect(() => {
    if (!viewer) return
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
        viewer.flyTo(picked.id)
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
