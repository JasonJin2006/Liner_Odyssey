import { useMemo } from 'react'
import { useVesselStore } from '../../stores/vesselStore'
import { usePortStore } from '../../stores/portStore'
import { useGlobalStore } from '../../stores/globalStore'
import { useCesiumStore } from '../../stores/cesiumStore'

const ROUTE_OVERRIDE_STORAGE_KEY = 'liner-odyssey-route-overrides'
type Waypoint = [number, number]

function saveRouteOverride(routeId: string, waypoints: Waypoint[]) {
  try {
    const raw = window.localStorage.getItem(ROUTE_OVERRIDE_STORAGE_KEY)
    const overrides = raw ? JSON.parse(raw) : {}
    window.localStorage.setItem(
      ROUTE_OVERRIDE_STORAGE_KEY,
      JSON.stringify({ ...overrides, [routeId]: waypoints }),
    )
  } catch {
    // 本地存储不可用时仍保留当前会话内的即时编辑。
  }
}

function clearRouteOverride(routeId: string) {
  try {
    const raw = window.localStorage.getItem(ROUTE_OVERRIDE_STORAGE_KEY)
    if (!raw) return
    const overrides = JSON.parse(raw)
    delete overrides[routeId]
    window.localStorage.setItem(ROUTE_OVERRIDE_STORAGE_KEY, JSON.stringify(overrides))
  } catch {
    // ignore
  }
}

export default function DetailsTab() {
  const { inspectedVessel } = useVesselStore()
  const { inspectedPort } = usePortStore()
  const selectedEntity = useCesiumStore((s) => s.selectedEntity)
  const routes = useCesiumStore((s) => s.routes)
  const updateRouteWaypoints = useCesiumStore((s) => s.updateRouteWaypoints)
  const setActiveRightTab = useGlobalStore((s) => s.setActiveRightTab)
  const selectedRoute = useMemo(
    () => selectedEntity?.type === 'route'
      ? routes.find((route) => route.id === selectedEntity.id)
      : undefined,
    [routes, selectedEntity],
  )

  const applyWaypoints = (routeId: string, waypoints: Waypoint[]) => {
    if (waypoints.length < 2) return
    updateRouteWaypoints(routeId, waypoints)
    saveRouteOverride(routeId, waypoints)
  }

  const updateWaypoint = (index: number, axis: 0 | 1, value: string) => {
    if (!selectedRoute) return
    const number = Number(value)
    if (!Number.isFinite(number)) return
    const next = selectedRoute.waypoints.map((waypoint) => [...waypoint] as Waypoint)
    next[index][axis] = axis === 0
      ? Math.max(-180, Math.min(180, number))
      : Math.max(-85, Math.min(85, number))
    applyWaypoints(selectedRoute.id, next)
  }

  const addWaypointAfter = (index: number) => {
    if (!selectedRoute) return
    const current = selectedRoute.waypoints[index]
    const nextPoint = selectedRoute.waypoints[index + 1] ?? current
    if (!current) return
    const inserted: Waypoint = [
      Number(((current[0] + nextPoint[0]) / 2).toFixed(4)),
      Number(((current[1] + nextPoint[1]) / 2).toFixed(4)),
    ]
    const next = [
      ...selectedRoute.waypoints.slice(0, index + 1),
      inserted,
      ...selectedRoute.waypoints.slice(index + 1),
    ] as Waypoint[]
    applyWaypoints(selectedRoute.id, next)
  }

  const removeWaypoint = (index: number) => {
    if (!selectedRoute || selectedRoute.waypoints.length <= 2) return
    const next = selectedRoute.waypoints.filter((_, waypointIndex) => waypointIndex !== index) as Waypoint[]
    applyWaypoints(selectedRoute.id, next)
  }

  const resetRouteOverride = () => {
    if (!selectedRoute) return
    clearRouteOverride(selectedRoute.id)
    window.dispatchEvent(new Event('liner-odyssey-world-mode-change'))
  }

  if (!inspectedVessel && !inspectedPort && !selectedEntity) {
    return (
      <div>
        <div style={{ color: '#8899bb', fontSize: 11, textTransform: 'uppercase', letterSpacing: 1, marginBottom: 12 }}>
          实体详情
        </div>
        <div style={{ color: '#445', fontSize: 13, textAlign: 'center', padding: '24px 0' }}>
          点击地图上的船舶、港口或航线查看详情
        </div>
      </div>
    )
  }

  return (
    <div>
      <div style={{ color: '#8899bb', fontSize: 11, textTransform: 'uppercase', letterSpacing: 1, marginBottom: 12 }}>
        实体详情
      </div>

      {inspectedVessel && (
        <div
          style={{
            background: 'rgba(68,136,255,0.06)',
            border: '1px solid rgba(68,136,255,0.15)',
            borderRadius: 8,
            padding: 12,
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
            <span style={{ color: '#eef', fontSize: 14, fontWeight: 'bold' }}>
              {inspectedVessel.name}
            </span>
            <span
              style={{
                fontSize: 10,
                padding: '2px 6px',
                borderRadius: 4,
                background: inspectedVessel.status === 'at_sea' ? 'rgba(68,255,136,0.15)' : 'rgba(68,136,255,0.15)',
                color: inspectedVessel.status === 'at_sea' ? '#44ff88' : '#4488ff',
              }}
            >
              {inspectedVessel.status === 'at_sea' ? '航行中' : '在港'}
            </span>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '4px 12px', fontSize: 12 }}>
            <DetailRow label="类型" value={inspectedVessel.type} />
            <DetailRow label="容量" value={`${inspectedVessel.capacity.toLocaleString()} TEU`} />
            <DetailRow label="航速" value={`${inspectedVessel.speed} kn`} />
            <DetailRow label="燃油" value={`${inspectedVessel.fuelLevel}%`} />
            <DetailRow label="航线" value={inspectedVessel.voyage} />
            <DetailRow label="ETA" value={inspectedVessel.eta} />
          </div>
        </div>
      )}

      {inspectedPort && (
        <div
          style={{
            background: 'rgba(255,170,0,0.06)',
            border: '1px solid rgba(255,170,0,0.15)',
            borderRadius: 8,
            padding: 12,
            marginTop: inspectedVessel ? 8 : 0,
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
            <span style={{ color: '#eef', fontSize: 14, fontWeight: 'bold' }}>
              {inspectedPort.name}
            </span>
            <span
              style={{
                fontSize: 10,
                padding: '2px 6px',
                borderRadius: 4,
                background:
                  inspectedPort.status === 'active'
                    ? 'rgba(68,255,136,0.15)'
                    : inspectedPort.status === 'congested'
                      ? 'rgba(255,170,0,0.15)'
                      : 'rgba(255,68,68,0.15)',
                color:
                  inspectedPort.status === 'active'
                    ? '#44ff88'
                    : inspectedPort.status === 'congested'
                      ? '#ffaa00'
                      : '#ff4444',
              }}
            >
              {inspectedPort.status === 'active' ? '正常' : inspectedPort.status === 'congested' ? '拥堵' : '关闭'}
            </span>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '4px 12px', fontSize: 12 }}>
            <DetailRow label="区域" value={inspectedPort.region} />
            <DetailRow label="拥堵指数" value={`${(inspectedPort.congestion * 100).toFixed(0)}%`} />
            <DetailRow label="泊位利用率" value={`${(inspectedPort.berthUtilization * 100).toFixed(0)}%`} />
            <DetailRow label="等待船舶" value={`${inspectedPort.waitingVessels}`} />
          </div>
        </div>
      )}

      {selectedEntity?.type === 'route' && (
        <div
          style={{
            background: 'rgba(56,189,248,0.06)',
            border: '1px solid rgba(56,189,248,0.16)',
            borderRadius: 8,
            padding: 12,
            marginTop: inspectedVessel || inspectedPort ? 8 : 0,
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
            <span style={{ color: '#eef', fontSize: 14, fontWeight: 'bold' }}>
              {selectedEntity.title}
            </span>
            <span
              style={{
                fontSize: 10,
                padding: '2px 6px',
                borderRadius: 4,
                background: selectedEntity.data.active ? 'rgba(68,255,136,0.15)' : 'rgba(148,163,184,0.13)',
                color: selectedEntity.data.active ? '#44ff88' : '#94a3b8',
              }}
            >
              {selectedEntity.data.active ? '活跃' : '停用'}
            </span>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '4px 12px', fontSize: 12 }}>
            <DetailRow label="起点" value={String(selectedEntity.data.fromPort ?? '-')} />
            <DetailRow label="终点" value={String(selectedEntity.data.toPort ?? '-')} />
            <DetailRow label="航路点" value={`${selectedRoute?.waypoints.length ?? selectedEntity.data.waypoints ?? 0}`} />
            <DetailRow
              label="利用率"
              value={
                typeof selectedEntity.data.utilization === 'number'
                  ? `${(selectedEntity.data.utilization * 100).toFixed(0)}%`
                  : '-'
              }
            />
          </div>
          {selectedRoute && (
            <div style={{ marginTop: 12 }}>
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  marginBottom: 8,
                }}
              >
                <span style={{ color: '#8fa8b5', fontSize: 11, fontWeight: 700 }}>航线轨迹微调</span>
                <button
                  onClick={resetRouteOverride}
                  style={{
                    height: 24,
                    borderRadius: 5,
                    border: '1px solid rgba(148,163,184,0.18)',
                    background: 'rgba(15,23,42,0.45)',
                    color: '#94a3b8',
                    cursor: 'pointer',
                    fontSize: 11,
                  }}
                >
                  恢复自动
                </button>
              </div>
              <div style={{ display: 'grid', gap: 6 }}>
                {selectedRoute.waypoints.map((waypoint, index) => (
                  <div
                    key={`${selectedRoute.id}-${index}`}
                    style={{
                      display: 'grid',
                      gridTemplateColumns: '22px 1fr 1fr 42px 42px',
                      gap: 5,
                      alignItems: 'center',
                    }}
                  >
                    <span style={{ color: '#6d8390', fontSize: 11 }}>{index + 1}</span>
                    <input
                      value={waypoint[0]}
                      onChange={(event) => updateWaypoint(index, 0, event.target.value)}
                      title="经度"
                      style={routeInputStyle}
                    />
                    <input
                      value={waypoint[1]}
                      onChange={(event) => updateWaypoint(index, 1, event.target.value)}
                      title="纬度"
                      style={routeInputStyle}
                    />
                    <button
                      onClick={() => addWaypointAfter(index)}
                      disabled={index >= selectedRoute.waypoints.length - 1}
                      style={{
                        ...routeMiniButtonStyle,
                        opacity: index >= selectedRoute.waypoints.length - 1 ? 0.35 : 1,
                        cursor: index >= selectedRoute.waypoints.length - 1 ? 'not-allowed' : 'pointer',
                      }}
                      title="在当前点和下一个点之间插入航路点"
                    >
                      插入
                    </button>
                    <button
                      onClick={() => removeWaypoint(index)}
                      disabled={selectedRoute.waypoints.length <= 2}
                      style={{
                        ...routeMiniButtonStyle,
                        opacity: selectedRoute.waypoints.length <= 2 ? 0.35 : 1,
                        cursor: selectedRoute.waypoints.length <= 2 ? 'not-allowed' : 'pointer',
                      }}
                      title="删除航路点"
                    >
                      删除
                    </button>
                  </div>
                ))}
              </div>
              <div style={{ marginTop: 7, color: '#6d8390', fontSize: 11, lineHeight: 1.45 }}>
                经度/纬度修改会立即更新地图，并保存在本地。“插入”会在当前点和下一个点之间增加中间点，用它把航线绕到海峡、运河或近岸外侧。
              </div>
            </div>
          )}
        </div>
      )}

      <div style={{ marginTop: 12, textAlign: 'center' }}>
        <button
          onClick={() => setActiveRightTab('analysis')}
          style={{
            background: 'rgba(68,136,255,0.1)',
            border: '1px solid rgba(68,136,255,0.2)',
            color: '#88bbff',
            borderRadius: 6,
            padding: '6px 16px',
            cursor: 'pointer',
            fontSize: 11,
          }}
        >
          查看详细分析 →
        </button>
      </div>
    </div>
  )
}

const routeInputStyle: React.CSSProperties = {
  width: '100%',
  minWidth: 0,
  height: 26,
  boxSizing: 'border-box',
  borderRadius: 5,
  border: '1px solid rgba(125,211,252,0.16)',
  background: 'rgba(3,10,18,0.48)',
  color: '#dff8ff',
  padding: '0 6px',
  fontSize: 11,
  outline: 'none',
}

const routeMiniButtonStyle: React.CSSProperties = {
  width: 42,
  height: 26,
  borderRadius: 5,
  border: '1px solid rgba(125,211,252,0.22)',
  background: 'rgba(14,165,233,0.12)',
  color: '#bae6fd',
  cursor: 'pointer',
  fontSize: 13,
  padding: 0,
}

function DetailRow({ label, value }: { label: string; value: string }) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between' }}>
      <span style={{ color: '#667' }}>{label}</span>
      <span style={{ color: '#ccd' }}>{value}</span>
    </div>
  )
}
