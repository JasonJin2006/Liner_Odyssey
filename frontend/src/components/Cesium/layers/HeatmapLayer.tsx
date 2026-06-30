import { useEffect } from 'react'
import { useCesiumStore } from '../../../stores/cesiumStore'
import { Color, Cartesian3 } from 'cesium'

interface HeatmapCell {
  longitude: number
  latitude: number
  intensity: number // 0-1
}

/**
 * HeatmapLayer 使用 Entity rectangle/grid 近似替代热力图。
 * 完全的 GPU 热力图需要 CesiumHeatmap 或自定义 Primitive。
 * 这是占位实现——Phase 3 会升级为真实热力图。
 */
export default function HeatmapLayer() {
  const { viewer, showHeatmap } = useCesiumStore()

  useEffect(() => {
    if (!viewer) return

    // 清除旧热力格
    const toRemove: any[] = []
    viewer.entities.values.forEach((entity: any) => {
      if (entity.id?.startsWith('heat-')) {
        toRemove.push(entity)
      }
    })
    toRemove.forEach((e) => viewer.entities.remove(e))

    if (!showHeatmap) return

    // 占位：在主要航线区域生成一些测试格
    const testCells: HeatmapCell[] = [
      { longitude: -70, latitude: 20, intensity: 0.8 },
      { longitude: -50, latitude: 15, intensity: 0.6 },
      { longitude: -30, latitude: 10, intensity: 0.4 },
      { longitude: 10, latitude: 36, intensity: 0.9 },
      { longitude: 30, latitude: 32, intensity: 0.7 },
      { longitude: 55, latitude: 25, intensity: 0.5 },
      { longitude: 80, latitude: 15, intensity: 0.3 },
      { longitude: 100, latitude: 5, intensity: 0.6 },
      { longitude: 115, latitude: -5, intensity: 0.8 },
      { longitude: 120, latitude: 25, intensity: 0.7 },
    ]

    for (let i = 0; i < testCells.length; i++) {
      const cell = testCells[i]
      const r = Math.round(255 * (1 - cell.intensity))
      const g = Math.round(255 * (0.2 + 0.8 * cell.intensity))
      const b = 50

      viewer.entities.add({
        id: `heat-${i}`,
        position: Cartesian3.fromDegrees(cell.longitude, cell.latitude, 0),
        ellipse: {
          semiMinorAxis: 150000,
          semiMajorAxis: 150000,
          material: Color.fromCssColorString(
            `rgba(${r}, ${g}, ${b}, ${0.15 + 0.35 * cell.intensity})`,
          ),
          outline: true,
          outlineColor: Color.fromCssColorString(
            `rgba(${r}, ${g}, ${b}, ${0.3 + 0.5 * cell.intensity})`,
          ),
          outlineWidth: 1,
        },
      })
    }
  }, [showHeatmap, viewer])

  return null
}
