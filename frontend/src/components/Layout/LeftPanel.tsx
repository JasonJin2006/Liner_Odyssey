import { useAlertStore } from '../../stores/alertStore'

export default function LeftPanel() {
  const { alerts, panelOpen, clearAlerts, setPanelOpen } = useAlertStore()
  const hasError = alerts.some((a) => a.type === 'error')

  return (
    <div
      style={{
        position: 'absolute',
        bottom: 20,
        left: 20,
        zIndex: 10,
      }}
    >
      {/* 折叠小球 */}
      <div
        onClick={() => setPanelOpen(true)}
        style={{
          width: 48,
          height: 48,
          borderRadius: '50%',
          background: hasError
            ? 'rgba(239,92,97,0.18)'
            : 'rgba(83,193,211,0.14)',
          border: `1px solid ${hasError ? 'rgba(239,92,97,0.54)' : 'rgba(105,213,229,0.36)'}`,
          cursor: 'pointer',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          position: 'relative',
          transition: 'all 0.2s',
          boxShadow: '0 16px 36px rgba(0,0,0,0.34), inset 0 1px 0 rgba(255,255,255,0.06)',
          opacity: panelOpen ? 0 : 1,
          pointerEvents: panelOpen ? 'none' : 'auto',
          transform: panelOpen ? 'scale(0.5)' : 'scale(1)',
        }}
      >
        <svg
          width="20"
          height="20"
          viewBox="0 0 24 24"
          fill="none"
          stroke={hasError ? '#ef5c61' : '#a7c9d4'}
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" />
          <path d="M13.73 21a2 2 0 0 1-3.46 0" />
        </svg>
        {alerts.length > 0 && (
          <span
            style={{
              position: 'absolute',
              top: -4,
              right: -4,
              minWidth: 18,
              height: 18,
              borderRadius: 9,
              background: hasError ? '#ef5c61' : '#53c1d3',
              color: '#fff',
              fontSize: 10,
              fontWeight: 'bold',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              padding: '0 4px',
            }}
          >
            {alerts.length > 99 ? '99+' : alerts.length}
          </span>
        )}
      </div>

      {/* 展开面板 */}
      <div
        style={{
          position: 'absolute',
          bottom: 0,
          left: 0,
          width: 320,
          maxHeight: '33.33vh',
          background:
            'linear-gradient(180deg, rgba(13,30,43,0.92), rgba(5,13,22,0.9))',
          border: '1px solid rgba(119,209,224,0.2)',
          borderRadius: 10,
          backdropFilter: 'blur(18px) saturate(130%)',
          boxShadow:
            '0 22px 56px rgba(0,0,0,0.42), inset 0 1px 0 rgba(255,255,255,0.06)',
          display: 'flex',
          flexDirection: 'column',
          overflow: 'hidden',
          transition: 'all 0.25s ease',
          opacity: panelOpen ? 1 : 0,
          pointerEvents: panelOpen ? 'auto' : 'none',
          transform: panelOpen ? 'scale(1)' : 'scale(0.8)',
          transformOrigin: 'bottom left',
        }}
      >
        {/* 标题 */}
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '12px 16px',
            borderBottom: '1px solid rgba(255,255,255,0.07)',
          }}
        >
          <span
            style={{
              color: '#8fa8b5',
              fontSize: 12,
              textTransform: 'uppercase',
              letterSpacing: 0,
              fontWeight: 700,
            }}
          >
            系统事件
          </span>
          <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
            <span style={{ color: '#6d8390', fontSize: 11 }}>
              {alerts.length} 条
            </span>
            <button
              onClick={clearAlerts}
              style={{
                background: 'rgba(255,255,255,0.045)',
                border: '1px solid rgba(137,200,210,0.14)',
                color: '#8fa8b5',
                borderRadius: 4,
                padding: '2px 8px',
                cursor: 'pointer',
                fontSize: 11,
              }}
            >
              清空
            </button>
            <button
              onClick={() => setPanelOpen(false)}
              style={{
                background: 'transparent',
                border: 'none',
                color: '#8fa8b5',
                cursor: 'pointer',
                fontSize: 16,
                padding: '0 4px',
              }}
            >
              ✕
            </button>
          </div>
        </div>

        {/* 列表 */}
        <div
          style={{
            flex: 1,
            overflowY: 'auto',
            padding: '4px 16px',
            maxHeight: 'calc(33.33vh - 50px)',
            minHeight: 36,
          }}
        >
          {alerts.length === 0 && (
            <div
              style={{
                color: '#536775',
                fontSize: 13,
                textAlign: 'center',
                padding: '8px 0',
              }}
            >
              暂无事件
            </div>
          )}
          {alerts.map((alert) => {
            const dotColor =
              alert.type === 'info'
                ? '#53c1d3'
                : alert.type === 'warning'
                  ? '#e8b44a'
                  : '#ef5c61'
            return (
              <div
                key={alert.id}
                style={{
                  display: 'flex',
                  alignItems: 'flex-start',
                  gap: 8,
                  padding: '6px 0',
                  borderBottom: '1px solid rgba(255,255,255,0.04)',
                  fontSize: 13,
                }}
              >
                <span
                  style={{
                    width: 8,
                    height: 8,
                    borderRadius: '50%',
                    background: dotColor,
                    marginTop: 4,
                    flexShrink: 0,
                  }}
                />
                <span style={{ color: '#d7e7ee', flex: 1 }}>
                  {alert.message}
                </span>
                <span
                  style={{
                    color: '#6d8390',
                    fontSize: 11,
                    whiteSpace: 'nowrap',
                    flexShrink: 0,
                  }}
                >
                  {alert.time}
                </span>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
