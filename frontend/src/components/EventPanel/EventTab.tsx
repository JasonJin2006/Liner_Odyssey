import { useGlobalStore } from '../../stores/globalStore'

export default function EventTab() {
  const { simEvents, clearSimEvents } = useGlobalStore()

  return (
    <div>
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          marginBottom: 12,
        }}
      >
        <span style={{ color: '#8899bb', fontSize: 11, textTransform: 'uppercase', letterSpacing: 1 }}>
          仿真事件流
        </span>
        <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
          <span style={{ color: '#556', fontSize: 10 }}>{simEvents.length} 条</span>
          <button
            onClick={clearSimEvents}
            style={{
              background: 'rgba(255,255,255,0.06)',
              border: '1px solid rgba(255,255,255,0.1)',
              color: '#667',
              borderRadius: 4,
              padding: '2px 8px',
              cursor: 'pointer',
              fontSize: 11,
            }}
          >
            清空
          </button>
        </div>
      </div>

      {simEvents.length === 0 && (
        <div style={{ color: '#445', fontSize: 13, textAlign: 'center', padding: '16px 0' }}>
          暂无事件
        </div>
      )}

      <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
        {simEvents.map((ev) => {
          const dotColor =
            ev.severity === 'critical'
              ? '#ff4444'
              : ev.severity === 'error'
                ? '#ff8844'
                : ev.severity === 'warning'
                  ? '#ffaa00'
                  : '#4488ff'

          const dayStr = ev.simTimeDays != null
            ? `第 ${ev.simTimeDays.toFixed(1)} 天`
            : ''
          const sourceStr = ev.source ? `[${ev.source}]` : ''
          const entityStr = [
            ev.vesselId ? `🚢 ${ev.vesselId}` : '',
            ev.portId ? `⚓ ${ev.portId}` : '',
          ].filter(Boolean).join(' · ')

          return (
            <div
              key={ev.id}
              style={{
                display: 'flex',
                alignItems: 'flex-start',
                gap: 8,
                padding: '6px 0',
                borderBottom: '1px solid rgba(255,255,255,0.04)',
                fontSize: 12,
              }}
            >
              <span
                style={{
                  width: 6,
                  height: 6,
                  borderRadius: '50%',
                  background: dotColor,
                  marginTop: 5,
                  flexShrink: 0,
                }}
              />
              <div style={{ flex: 1, minWidth: 0 }}>
                <span style={{ color: '#ccd' }}>{ev.message}</span>
                <div style={{ color: '#556', fontSize: 10, marginTop: 2, display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                  {dayStr && <span>{dayStr}</span>}
                  {sourceStr && <span>{sourceStr}</span>}
                  {entityStr && <span>{entityStr}</span>}
                  <span>{formatTime(ev.time)}</span>
                </div>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}

function formatTime(time: string): string {
  try {
    const d = new Date(time)
    if (isNaN(d.getTime())) return time
    return d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
  } catch {
    return time
  }
}
