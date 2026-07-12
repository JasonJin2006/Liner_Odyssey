import type { ReactNode } from 'react'
import { useEffect, useState } from 'react'
import api, { worldApi } from '../../api/client'
import { useAlertStore } from '../../stores/alertStore'
import { useCesiumStore } from '../../stores/cesiumStore'
import { useGlobalStore } from '../../stores/globalStore'
import { useSimulationStore } from '../../stores/simulationStore'

function PanelSection({
  title,
  children,
}: {
  title: string
  children: ReactNode
}) {
  return (
    <section style={{ marginBottom: 16 }}>
      <div style={{ color: '#8fa8b5', fontSize: 11, marginBottom: 8, fontWeight: 700 }}>
        {title}
      </div>
      {children}
    </section>
  )
}

function MetricCard({
  label,
  value,
  accent = '#61c7dd',
}: {
  label: string
  value: string | number
  accent?: string
}) {
  return (
    <div
      style={{
        minHeight: 58,
        background: 'linear-gradient(180deg, rgba(255,255,255,0.055), rgba(255,255,255,0.025))',
        border: '1px solid rgba(137,200,210,0.12)',
        borderRadius: 7,
        padding: '10px 11px',
        boxShadow: 'inset 0 1px 0 rgba(255,255,255,0.05)',
      }}
    >
      <div style={{ color: '#6d8390', fontSize: 10, marginBottom: 5 }}>{label}</div>
      <div style={{ color: accent, fontSize: 18, fontWeight: 750, lineHeight: 1.15 }}>{value}</div>
    </div>
  )
}

function StatusRow({ label, value }: { label: string; value: string }) {
  return (
    <div
      style={{
        display: 'flex',
        justifyContent: 'space-between',
        gap: 12,
        padding: '8px 0',
        borderBottom: '1px solid rgba(255,255,255,0.06)',
        color: '#8fa8b5',
        fontSize: 12,
      }}
    >
      <span>{label}</span>
      <span style={{ color: '#d7f7ff', textAlign: 'right' }}>{value}</span>
    </div>
  )
}

function formatSignalTime(value?: string) {
  if (!value) return '刚刚'
  if (/^\d{2}:\d{2}$/.test(value)) return value
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleTimeString('zh-CN', { hour12: false })
}

interface DataSourceStatus {
  active_mode?: string
  available_modes?: string[]
  truth_mix?: Record<string, string>
  world_port_index?: {
    ready?: boolean
    matched?: number
    fallback?: number
    total?: number
    records_fetched?: number
    generated_at?: string
    misses?: { code: string; name: string }[]
  }
  ais_file?: {
    ready?: boolean
    records?: number
    matched?: number
    unmatched?: number
    latest_timestamp?: string
    unmatched_keys?: string[]
  }
  aisstream?: {
    enabled?: boolean
    configured?: boolean
    running?: boolean
    connected?: boolean
    positions?: number
    last_message_at?: string
    last_error?: string
  }
}

const WORLD_MODE_LABELS: Record<string, string> = {
  simulation: '仿真',
  live_ais: 'AIS',
}

type WorldMode = 'simulation' | 'live_ais'

function normalizeWorldMode(value?: string): WorldMode {
  return value === 'live_ais' ? 'live_ais' : 'simulation'
}

export default function DashboardTab() {
  const { online } = useSimulationStore()
  const {
    ports,
    routes,
    vessels,
    showPorts,
    showVessels,
    showRoutes,
    showECA,
    showHeatmap,
    showPortLabels,
    showVesselLabels,
    lastDataRefreshAt,
    lastDataError,
  } = useCesiumStore()
  const { analysisWorld, simEvents } = useGlobalStore()
  const alerts = useAlertStore((s) => s.alerts)
  const [dataSourceStatus, setDataSourceStatus] = useState<DataSourceStatus | null>(null)
  const [modeError, setModeError] = useState('')
  const [switchingMode, setSwitchingMode] = useState(false)

  const refreshDataSourceStatus = () => {
    api.get('/data-sources')
      .then((res) => {
        setDataSourceStatus(res.data)
      })
      .catch(() => {
        setDataSourceStatus(null)
      })
  }

  useEffect(() => {
    refreshDataSourceStatus()
  }, [])

  const switchWorldMode = async (nextMode: 'simulation' | 'live_ais') => {
    setSwitchingMode(true)
    setModeError('')
    try {
      await worldApi.setMode(nextMode)
      refreshDataSourceStatus()
      window.dispatchEvent(new Event('liner-odyssey-world-mode-change'))
    } catch (error: any) {
      setModeError(error?.response?.data?.detail ?? '模式切换失败')
    } finally {
      setSwitchingMode(false)
    }
  }

  const activeLayers = [
    showRoutes && '航线',
    showPorts && '港口',
    showVessels && '船舶',
    showPortLabels && '港名',
    showVesselLabels && '船名',
    showECA && 'ECA',
    showHeatmap && '热力',
  ].filter(Boolean)
  const recentSignals = [...alerts.slice(-2), ...simEvents.slice(-3)].slice(-4).reverse()
  const sources = analysisWorld.data_sources?.slice(0, 3) ?? ['内置样例港口/航线/船队']
  const freshness = analysisWorld.data_freshness ?? 'static_code_seed'
  const wpi = dataSourceStatus?.world_port_index
  const ais = dataSourceStatus?.ais_file
  const aisstream = dataSourceStatus?.aisstream
  const mode = normalizeWorldMode(dataSourceStatus?.active_mode ?? analysisWorld.data_mode)
  const wpiSummary = wpi?.ready
    ? `${wpi.matched ?? 0}/${wpi.total ?? 0} WPI 匹配，${wpi.fallback ?? 0} fallback`
    : '未生成 WPI 缓存'
  const aisSummary = ais?.ready
    ? `${ais.matched ?? 0}/${ais.records ?? 0} AIS 匹配`
    : '未接入 AIS 文件'
  const aisstreamSummary = aisstream?.enabled
    ? `${aisstream.connected ? '已连接' : '未连接'}，${aisstream.positions ?? 0} 船`
    : aisstream?.configured
      ? '已配置，未启用'
      : '未配置'
  const activeAisSource = aisstream?.enabled || aisstream?.configured
    ? 'AISStream'
    : ais?.ready
      ? '本地 AIS 文件'
      : '未选择'
  const aisSourceStatus = aisstream?.enabled || aisstream?.configured
    ? aisstreamSummary
    : aisSummary
  const aisSourceDetailRows = activeAisSource === 'AISStream'
    ? [
      ['源类型', '实时 WebSocket'],
      ['连接状态', aisstream?.connected ? '在线' : aisstream?.running ? '连接中' : '离线'],
      ['缓存船位', `${aisstream?.positions ?? 0}`],
      ['更新时间', aisstream?.last_message_at ? formatSignalTime(aisstream.last_message_at) : '等待消息'],
    ]
    : activeAisSource === '本地 AIS 文件'
      ? [
        ['源类型', '静态 AIS 文件'],
        ['匹配船位', aisSummary],
        ['更新时间', ais?.latest_timestamp ? formatSignalTime(ais.latest_timestamp) : '等待数据'],
      ]
      : [
        ['源类型', '未配置'],
        ['连接状态', '无 AIS 源'],
      ]
  const truthMix = dataSourceStatus?.truth_mix ?? analysisWorld.truth_mix ?? {}

  return (
    <div>
      <PanelSection title="数据态势">
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 8 }}>
          <MetricCard label="港口" value={ports.length} />
          <MetricCard label="航线" value={routes.length} />
          <MetricCard label="船舶" value={vessels.length} />
        </div>
      </PanelSection>

      <PanelSection title="数据来源">
        <div
          style={{
            background: 'rgba(7,18,28,0.62)',
            border: '1px solid rgba(137,200,210,0.12)',
            borderRadius: 7,
            padding: '10px 12px',
          }}
        >
          <StatusRow label="当前模式" value={WORLD_MODE_LABELS[mode]} />
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: 6, margin: '8px 0 6px' }}>
            {(['simulation', 'live_ais'] as const).map((item) => {
              const active = mode === item
              return (
                <button
                  key={item}
                  disabled={switchingMode}
                  onClick={() => switchWorldMode(item)}
                  style={{
                    height: 28,
                    borderRadius: 6,
                    border: `1px solid ${active ? 'rgba(125,211,252,0.58)' : 'rgba(148,163,184,0.16)'}`,
                    background: active ? 'rgba(14,165,233,0.18)' : 'rgba(15,23,42,0.48)',
                    color: active ? '#e0f2fe' : '#94a3b8',
                    cursor: switchingMode ? 'wait' : 'pointer',
                    fontSize: 11,
                  }}
                >
                  {WORLD_MODE_LABELS[item]}
                </button>
              )
            })}
          </div>
          {modeError && (
            <div style={{ color: '#fca5a5', fontSize: 11, lineHeight: 1.45, marginBottom: 6 }}>
              {modeError}
            </div>
          )}
          <StatusRow label="数据新鲜度" value={freshness} />
          <StatusRow label="WPI 港口" value={wpiSummary} />
          <StatusRow label="当前 AIS 源" value={activeAisSource} />
          <StatusRow label="AIS 源状态" value={aisSourceStatus} />
          {wpi?.records_fetched !== undefined && (
            <StatusRow label="WPI 记录" value={`${wpi.records_fetched}`} />
          )}
          {wpi?.generated_at && (
            <StatusRow label="WPI 生成" value={formatSignalTime(wpi.generated_at)} />
          )}
          {ais?.latest_timestamp && (
            <StatusRow label="AIS 文件时间" value={formatSignalTime(ais.latest_timestamp)} />
          )}
          {aisstream?.last_message_at && (
            <StatusRow label="实时源时间" value={formatSignalTime(aisstream.last_message_at)} />
          )}
          <div
            style={{
              marginTop: 8,
              padding: '8px 10px',
              borderRadius: 7,
              border: '1px solid rgba(125,211,252,0.12)',
              background: 'rgba(3,10,18,0.34)',
            }}
          >
            <div style={{ color: '#8fa8b5', fontSize: 11, fontWeight: 700, marginBottom: 4 }}>
              AIS 源详情
            </div>
            {aisSourceDetailRows.map(([label, value]) => (
              <StatusRow key={label} label={label} value={value} />
            ))}
          </div>
          <StatusRow label="后端连接" value={online ? '在线' : '离线'} />
          <StatusRow
            label="最近刷新"
            value={
              lastDataRefreshAt
                ? new Date(lastDataRefreshAt).toLocaleTimeString('zh-CN', { hour12: false })
                : '等待数据'
            }
          />
          {lastDataError && <StatusRow label="数据异常" value={lastDataError} />}
          <div style={{ marginTop: 9, color: '#78909c', fontSize: 11, lineHeight: 1.55 }}>
            来源: {sources.join(' / ')}
          </div>
          <div style={{ marginTop: 5, color: '#78909c', fontSize: 11, lineHeight: 1.55 }}>
            {analysisWorld.source_note ?? '当前仍以样例世界模型为主，港口坐标已按真实港区位置校准。'}
          </div>
          {wpi?.misses && wpi.misses.length > 0 && (
            <div style={{ marginTop: 5, color: '#c9a55c', fontSize: 11, lineHeight: 1.55 }}>
              未匹配: {wpi.misses.map((item) => item.code).join(' / ')}
            </div>
          )}
          {ais?.unmatched_keys && ais.unmatched_keys.length > 0 && (
            <div style={{ marginTop: 5, color: '#c9a55c', fontSize: 11, lineHeight: 1.55 }}>
              AIS 未匹配: {ais.unmatched_keys.join(' / ')}
            </div>
          )}
          {aisstream?.last_error && (
            <div style={{ marginTop: 5, color: '#fca5a5', fontSize: 11, lineHeight: 1.55 }}>
              当前 AIS 源: {aisstream.last_error}
            </div>
          )}
        </div>
      </PanelSection>

      <PanelSection title="真实度构成">
        <div style={{ display: 'grid', gap: 7 }}>
          {Object.entries(truthMix).map(([key, value]) => (
            <div
              key={key}
              style={{
                background: 'rgba(255,255,255,0.035)',
                border: '1px solid rgba(255,255,255,0.07)',
                borderRadius: 7,
                padding: '8px 9px',
              }}
            >
              <div style={{ color: '#6d8390', fontSize: 10, marginBottom: 3 }}>{key}</div>
              <div style={{ color: '#d7f7ff', fontSize: 12, lineHeight: 1.45 }}>
                {String(value)}
              </div>
            </div>
          ))}
        </div>
      </PanelSection>

      <PanelSection title="图层状态">
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
          {activeLayers.map((layer) => (
            <span
              key={String(layer)}
              style={{
                border: '1px solid rgba(97,199,221,0.22)',
                background: 'rgba(97,199,221,0.08)',
                color: '#bfefff',
                borderRadius: 6,
                padding: '5px 8px',
                fontSize: 11,
              }}
            >
              {layer}
            </span>
          ))}
        </div>
      </PanelSection>

      <PanelSection title="最近信号">
        <div style={{ display: 'grid', gap: 7 }}>
          {recentSignals.length === 0 ? (
            <div style={{ color: '#6d8390', fontSize: 12 }}>暂无事件</div>
          ) : (
            recentSignals.map((item: any) => (
              <div
                key={item.id}
                style={{
                  background: 'rgba(255,255,255,0.035)',
                  border: '1px solid rgba(255,255,255,0.07)',
                  borderRadius: 7,
                  padding: '8px 9px',
                  color: '#d7f7ff',
                  fontSize: 12,
                  lineHeight: 1.45,
                }}
              >
                <div style={{ color: '#6d8390', fontSize: 10, marginBottom: 3 }}>
                  {formatSignalTime(item.time)}
                </div>
                {item.message}
              </div>
            ))
          )}
        </div>
      </PanelSection>
    </div>
  )
}
