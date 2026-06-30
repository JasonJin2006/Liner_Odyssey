import { useCesiumStore } from '../../../stores/cesiumStore'
import { useVesselStore } from '../../../stores/vesselStore'
import { useGlobalStore } from '../../../stores/globalStore'
import {
  Cartesian3,
  Color,
  Math as CesiumMath,
  VerticalOrigin,
  HorizontalOrigin,
  LabelStyle,
  ScreenSpaceEventHandler,
  ScreenSpaceEventType,
  NearFarScalar,
  Cartesian2,
} from 'cesium'
import { useEffect, useRef } from 'react'
import type { Entity, Viewer as CesiumViewer } from 'cesium'

function lookupEntity(viewer: CesiumViewer, id: string): Entity | undefined {
  return viewer.entities.getById(id) ?? undefined
}

export default function VesselLayer() {
  const { viewer, showVesselLabels } = useCesiumStore()
  const vessels = useVesselStore((s) => s.vessels)
  const selectVessel = useVesselStore((s) => s.selectVessel)
  const inspectVessel = useVesselStore((s) => s.inspectVessel)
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
      const pos = Cartesian3.fromDegrees(v.position.longitude, v.position.latitude, 0)
      const heading = CesiumMath.toRadians(v.position.heading)

      if (existing) {
        ;(existing.position as any).setValue(pos)
        if (existing.label) {
          ;(existing.label as any).text = showVesselLabels ? v.name : ''
        }
      } else {
        const entity = entities.add({
          id: `vessel-${v.id}`,
          position: pos,
          point: {
            pixelSize: 8,
            color: Color.fromCssColorString('#44ff88'),
            outlineColor: Color.fromCssColorString('#003311'),
            outlineWidth: 2,
          },
          label: {
            text: showVesselLabels ? v.name : '',
            font: '11px sans-serif',
            fillColor: Color.fromCssColorString('#ffffff'),
            outlineColor: Color.fromCssColorString('#000000'),
            outlineWidth: 1,
            style: LabelStyle.FILL_AND_OUTLINE,
            verticalOrigin: VerticalOrigin.BOTTOM,
            horizontalOrigin: HorizontalOrigin.CENTER,
            pixelOffset: new Cartesian2(0, -12),
          },
        })
        entityRefs.current.set(v.id, entity)
      }
    }
  }, [vessels, viewer, showVesselLabels])

  // 点击拾取
  useEffect(() => {
    if (!viewer) return
    const handler = new ScreenSpaceEventHandler(viewer.scene.canvas)
    handler.setInputAction((click: any) => {
      const picked = viewer.scene.pick(click.position)
      if (picked && picked.id && typeof picked.id.id === 'string' && picked.id.id.startsWith('vessel-')) {
        const id = picked.id.id.replace('vessel-', '')
        selectVessel(id)
        inspectVessel(vessels.find((v) => v.id === id) ?? null)
        setActiveRightTab('details')
        setRightPanelOpen(true)
      }
    }, ScreenSpaceEventType.LEFT_CLICK)
    return () => handler.destroy()
  }, [viewer, vessels, selectVessel, inspectVessel, setActiveRightTab, setRightPanelOpen])

  return null
}
