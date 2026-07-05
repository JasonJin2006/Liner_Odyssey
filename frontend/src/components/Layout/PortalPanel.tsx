import type { ReactNode } from 'react'
import { useGlobalStore } from '../../stores/globalStore'
import type { RightTab } from '../../types'

const TABS: { key: RightTab; label: string }[] = [
  { key: 'dashboard', label: '总览' },
  { key: 'events', label: '事件' },
  { key: 'analysis', label: '分析' },
  { key: 'details', label: '详情' },
]

interface PortalPanelProps {
  children: ReactNode
}

export default function PortalPanel({ children }: PortalPanelProps) {
  const { activeRightTab, setActiveRightTab, rightPanelOpen, toggleRightPanel } =
    useGlobalStore()

  return (
    <>
      {/* 折叠/展开按钮 — 展开时贴在面板左边缘，收起时贴屏幕右边缘 */}
      <button
        onClick={toggleRightPanel}
        style={{
          position: 'absolute',
          right: rightPanelOpen ? 396 : 0,
          top: 82,
          zIndex: 15,
          width: 24,
          height: 36,
          borderRadius: '6px 0 0 6px',
          background: 'rgba(8, 19, 29, 0.9)',
          borderTop: '1px solid rgba(116, 205, 220, 0.18)',
          borderBottom: '1px solid rgba(116, 205, 220, 0.18)',
          borderLeft: '1px solid rgba(116, 205, 220, 0.18)',
          borderRight: rightPanelOpen ? 'none' : '1px solid rgba(116, 205, 220, 0.18)',
          color: '#8ba6b2',
          cursor: 'pointer',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          fontSize: 12,
          transition: 'right 0.2s',
          padding: 0,
        }}
      >
        <svg
          width="10"
          height="10"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          style={{
            transform: rightPanelOpen ? 'rotate(180deg)' : 'none',
            transition: 'transform 0.2s',
          }}
        >
          <polyline points="15 18 9 12 15 6" />
        </svg>
      </button>

      {/* 面板主体 */}
      <div
        style={{
          position: 'absolute',
          right: rightPanelOpen ? 16 : -400,
          top: 76,
          bottom: 48,
          width: 380,
          zIndex: 10,
          display: 'flex',
          flexDirection: 'column',
          background:
            'linear-gradient(180deg, rgba(13,30,43,0.92), rgba(5,13,22,0.9))',
          border: '1px solid rgba(119, 209, 224, 0.2)',
          borderRadius: 10,
          backdropFilter: 'blur(18px) saturate(130%)',
          boxShadow:
            '0 22px 56px rgba(0,0,0,0.42), inset 0 1px 0 rgba(255,255,255,0.06)',
          overflow: 'hidden',
          transition: 'right 0.25s ease',
        }}
      >
        {/* Tab 导航 */}
        <div
          style={{
            display: 'flex',
            borderBottom: '1px solid rgba(255,255,255,0.07)',
            flexShrink: 0,
            background: 'rgba(255,255,255,0.025)',
            padding: 6,
            gap: 4,
          }}
        >
          {TABS.map((tab) => {
            const active = activeRightTab === tab.key
            return (
              <button
                key={tab.key}
                onClick={() => setActiveRightTab(tab.key)}
                style={{
                  flex: 1,
                  padding: '8px 0',
                  background: active
                    ? 'linear-gradient(180deg, rgba(83,193,211,0.18), rgba(83,193,211,0.08))'
                    : 'transparent',
                  border: '1px solid',
                  borderColor: active ? 'rgba(105,213,229,0.24)' : 'transparent',
                  borderRadius: 6,
                  color: active ? '#effcff' : '#6d8390',
                  fontSize: 12,
                  fontWeight: active ? 700 : 500,
                  cursor: 'pointer',
                  letterSpacing: 0,
                  transition: 'all 0.15s',
                }}
              >
                {tab.label}
              </button>
            )
          })}
        </div>

        {/* 内容区 */}
        <div
          style={{
            flex: 1,
            overflowY: 'auto',
            padding: 18,
          }}
        >
          {children}
        </div>
      </div>
    </>
  )
}
