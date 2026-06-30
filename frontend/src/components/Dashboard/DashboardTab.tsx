import { useSimulationStore } from '../../stores/simulationStore'

export default function DashboardTab() {
  const { status, simTime, online } = useSimulationStore()

  const cards = [
    { label: '仿真状态', value: status === 'running' ? '运行中' : status === 'paused' ? '已暂停' : status === 'finished' ? '已完成' : '已停止', color: status === 'running' ? '#48d699' : '#8fa8b5' },
    { label: '仿真天数', value: `${Math.floor(simTime.days)}d`, color: '#61c7dd' },
    { label: '当前小时', value: `${String(Math.floor(simTime.hours % 24)).padStart(2, '0')}:00`, color: '#61c7dd' },
    { label: '运行速度', value: `${simTime.speed}x`, color: '#e8b44a' },
    { label: '后端连接', value: online ? '在线' : '离线', color: online ? '#48d699' : '#ef5c61' },
  ]

  return (
    <div>
      <div style={{ color: '#8fa8b5', fontSize: 11, textTransform: 'uppercase', letterSpacing: 0, marginBottom: 12, fontWeight: 700 }}>
        仿真总览
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
        {cards.map((c) => (
          <div
            key={c.label}
            style={{
              background:
                'linear-gradient(180deg, rgba(255,255,255,0.055), rgba(255,255,255,0.025))',
              border: '1px solid rgba(137,200,210,0.12)',
              borderRadius: 7,
              padding: '11px 12px',
              boxShadow: 'inset 0 1px 0 rgba(255,255,255,0.05)',
            }}
          >
            <div style={{ color: '#6d8390', fontSize: 10, marginBottom: 5 }}>{c.label}</div>
            <div style={{ color: c.color, fontSize: 18, fontWeight: 750 }}>{c.value}</div>
          </div>
        ))}
      </div>
    </div>
  )
}
