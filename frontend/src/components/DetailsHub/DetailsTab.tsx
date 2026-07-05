import { useVesselStore } from '../../stores/vesselStore'
import { usePortStore } from '../../stores/portStore'
import { useGlobalStore } from '../../stores/globalStore'
import { useCesiumStore } from '../../stores/cesiumStore'

export default function DetailsTab() {
  const { inspectedVessel } = useVesselStore()
  const { inspectedPort } = usePortStore()
  const selectedEntity = useCesiumStore((s) => s.selectedEntity)
  const setActiveRightTab = useGlobalStore((s) => s.setActiveRightTab)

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
            <DetailRow label="航路点" value={`${selectedEntity.data.waypoints ?? 0}`} />
            <DetailRow
              label="利用率"
              value={
                typeof selectedEntity.data.utilization === 'number'
                  ? `${(selectedEntity.data.utilization * 100).toFixed(0)}%`
                  : '-'
              }
            />
          </div>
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

function DetailRow({ label, value }: { label: string; value: string }) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between' }}>
      <span style={{ color: '#667' }}>{label}</span>
      <span style={{ color: '#ccd' }}>{value}</span>
    </div>
  )
}
