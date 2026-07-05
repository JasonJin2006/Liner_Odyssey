import { useGlobalStore } from '../../stores/globalStore'
import { useAlertStore } from '../../stores/alertStore'
import type { ReactNode } from 'react'

export default function EventTab() {
  const { simEvents, clearSimEvents } = useGlobalStore()
  const { alerts, clearAlerts } = useAlertStore()
  const clearAll = () => {
    clearAlerts()
    clearSimEvents()
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
        }}
      >
        <span style={{ color: '#8899bb', fontSize: 11, textTransform: 'uppercase', letterSpacing: 1 }}>
          事件中心
        </span>
        <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
          <span style={{ color: '#556', fontSize: 10 }}>{alerts.length + simEvents.length} 条</span>
          <button
            onClick={clearAll}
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

      <section>
        <SectionHeader title="系统事件" count={alerts.length} />
        {alerts.length === 0 && <EmptyState text="暂无系统事件" />}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
          {alerts.map((alert) => {
            const dotColor =
              alert.type === 'info'
                ? '#53c1d3'
                : alert.type === 'warning'
                  ? '#e8b44a'
                  : '#ef5c61'

            return (
              <EventRow key={alert.id} dotColor={dotColor}>
                <span style={{ color: '#ccd' }}>{alert.message}</span>
                <div style={{ color: '#556', fontSize: 10, marginTop: 2 }}>{alert.time}</div>
              </EventRow>
            )
          })}
        </div>
      </section>

      <section>
        <SectionHeader title="仿真事件流" count={simEvents.length} />
        {simEvents.length === 0 && <EmptyState text="暂无仿真事件" />}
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
              ev.vesselId ? `船舶 ${ev.vesselId}` : '',
              ev.portId ? `港口 ${ev.portId}` : '',
            ].filter(Boolean).join(' · ')

            return (
              <EventRow key={ev.id} dotColor={dotColor}>
                <span style={{ color: '#ccd' }}>{ev.message}</span>
                <div style={{ color: '#556', fontSize: 10, marginTop: 2, display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                  {dayStr && <span>{dayStr}</span>}
                  {sourceStr && <span>{sourceStr}</span>}
                  {entityStr && <span>{entityStr}</span>}
                  <span>{formatTime(ev.time)}</span>
                </div>
              </EventRow>
            )
          })}
        </div>
      </section>
    </div>
  )
}

function SectionHeader({ title, count }: { title: string; count: number }) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
      <span style={{ color: '#7f96a3', fontSize: 10, textTransform: 'uppercase', letterSpacing: 0, fontWeight: 700 }}>
        {title}
      </span>
      <span style={{ color: '#556', fontSize: 10 }}>{count} 条</span>
    </div>
  )
}

function EmptyState({ text }: { text: string }) {
  return (
    <div style={{ color: '#445', fontSize: 13, textAlign: 'center', padding: '12px 0' }}>
      {text}
    </div>
  )
}

function EventRow({ children, dotColor }: { children: ReactNode; dotColor: string }) {
  return (
    <div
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
        {children}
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
