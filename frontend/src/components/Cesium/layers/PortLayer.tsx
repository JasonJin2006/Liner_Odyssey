import { useEffect, useRef } from 'react'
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
} from 'cesium'
import type { Entity, Viewer as CesiumViewer } from 'cesium'

// ============================================================
// 港口区域 → 色点颜色映射
// ============================================================
const REGION_COLORS: Record<string, string> = {
  '东亚':         '#ff6b6b',  // 红
  '东南亚':       '#ffa726',  // 橙
  '南亚':         '#ab47bc',  // 紫
  '北欧':         '#42a5f5',  // 蓝
  '地中海':       '#26c6da',  // 青
  '美西':         '#66bb6a',  // 绿
  '美东':         '#ef5350',  // 亮红
  '美湾':         '#ff7043',  // 珊瑚
  '南美':         '#7e57c2',  // 紫罗兰
  '西非':         '#ffca28',  // 黄
  '东非':         '#8d6e63',  // 棕
  '中东':         '#26a69a',  // 青绿
  '大洋洲':       '#5c6bc0',  // 靛蓝
}

const DEFAULT_COLOR = '#78909c'

/** 根据泊位数决定色点大小 */
function getPointSize(totalBerths: number): number {
  if (totalBerths >= 15) return 12
  if (totalBerths >= 8) return 10
  if (totalBerths >= 4) return 8
  return 7
}

export default function PortLayer() {
  const { viewer, ready, showPortLabels, selectedEntity, selectEntity } = useCesiumStore()
  const ports = useCesiumStore((s) => s.ports)
  const portDetails = usePortStore((s) => s.ports)
  const selectPort = usePortStore((s) => s.selectPort)
  const inspectPort = usePortStore((s) => s.inspectPort)
  const inspectVessel = useVesselStore((s) => s.inspectVessel)
  const setActiveRightTab = useGlobalStore((s) => s.setActiveRightTab)
  const setRightPanelOpen = useGlobalStore((s) => s.setRightPanelOpen)
  const entityRefs = useRef<Map<string, Entity>>(new Map())

  // 核心渲染
  useEffect(() => {
    if (!viewer || !ready || ports.length === 0) return

    const entities = viewer.entities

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
      const pos = Cartesian3.fromDegrees(p.longitude, p.latitude, 80000)
      const selected = selectedEntity?.type === 'port' && selectedEntity.id === p.id
      const congestionColor = p.congestion >= 1.5
        ? '#ef4444'
        : p.congestion >= 1.2
          ? '#f59e0b'
          : (REGION_COLORS[p.region] ?? DEFAULT_COLOR)
      const pointSize = selected ? getPointSize(p.vesselsAtBerth) + 3 : getPointSize(p.vesselsAtBerth)
      const pointColor = Color.fromCssColorString(congestionColor).withAlpha(selected ? 0.98 : 0.86)
      const outlineColor = Color.fromCssColorString(selected ? '#fef08a' : '#e5f6ff').withAlpha(selected ? 1 : 0.88)

      if (existing) {
        ;(existing.position as any).setValue(pos)
        if (existing.point) {
          ;(existing.point as any).pixelSize = pointSize
          ;(existing.point as any).color = pointColor
          ;(existing.point as any).outlineColor = outlineColor
          ;(existing.point as any).outlineWidth = selected ? 2 : 1
        }
        if (existing.label) {
          ;(existing.label as any).text = showPortLabels ? p.name : ''
          ;(existing.label as any).font = selected ? '12px "Microsoft YaHei", sans-serif' : '10px "Microsoft YaHei", sans-serif'
        }
      } else {
        const entity = entities.add({
          id: `port-${p.id}`,
          position: pos,
          point: {
            pixelSize: pointSize,
            color: pointColor,
            outlineColor,
            outlineWidth: selected ? 2 : 1,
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
  }, [ports, viewer, ready, showPortLabels, selectedEntity])

  // 点击拾取
  useEffect(() => {
    if (!viewer || !ready) return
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
        selectEntity({
          type: 'port',
          id,
          title: port?.name ?? cesiumPort?.name ?? id,
          data: {
            region: port?.region ?? cesiumPort?.region,
            congestion: port?.congestion ?? cesiumPort?.congestion,
            berthUtilization: port?.berthUtilization,
            waitingVessels: port?.waitingVessels,
            longitude: port?.position.longitude ?? cesiumPort?.longitude,
            latitude: port?.position.latitude ?? cesiumPort?.latitude,
          },
        })
        viewer.flyTo(picked.id)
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
