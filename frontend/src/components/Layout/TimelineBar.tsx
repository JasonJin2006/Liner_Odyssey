import { useCallback, useEffect, useRef, useState } from 'react'
import { useSimulationStore } from '../../stores/simulationStore'
import { useAlertStore } from '../../stores/alertStore'
import { simulationApi, worldApi } from '../../api/client'

const SPEEDS = [1, 5, 30, 60]
const AIS_SOURCES = ['AISStream']
const BTN_STYLE_BASE: React.CSSProperties = {
  borderRadius: 5,
  minWidth: 34,
  height: 26,
  padding: '0 8px',
  cursor: 'pointer',
  fontSize: 11,
  border: '1px solid rgba(137, 200, 210, 0.16)',
  color: '#7f96a3',
  background: 'rgba(255,255,255,0.025)',
}

export default function TimelineBar() {
  const { status, simTime, online, setStatus, setSimTime } = useSimulationStore()
  const addAlert = useAlertStore((s) => s.addAlert)
  const [pendingAction, setPendingAction] = useState<'start' | 'pause' | 'stop' | 'speed' | null>(null)
  const [worldMode, setWorldMode] = useState<'simulation' | 'live_ais'>('simulation')
  const pendingActionRef = useRef<typeof pendingAction>(null)

  const controlsLocked = !online || status === 'finished' || pendingAction !== null

  useEffect(() => {
    const refreshMode = () => {
      worldApi.getMode()
        .then((res) => {
          const mode = res.data?.mode
          if (mode === 'simulation' || mode === 'live_ais') {
            setWorldMode(mode)
          }
        })
        .catch(() => undefined)
    }
    refreshMode()
    window.addEventListener('liner-odyssey-world-mode-change', refreshMode)
    return () => window.removeEventListener('liner-odyssey-world-mode-change', refreshMode)
  }, [])

  const beginAction = useCallback((action: NonNullable<typeof pendingAction>) => {
    if (pendingActionRef.current) return false
    pendingActionRef.current = action
    setPendingAction(action)
    return true
  }, [])

  const endAction = useCallback(() => {
    pendingActionRef.current = null
    setPendingAction(null)
  }, [])

  const handleStart = useCallback(async () => {
    if (!online || !beginAction('start')) return
    try {
      const res = await simulationApi.start()
      const d = res.data
      setStatus(d.status)
      if (d.sim_time) {
        setSimTime({
          hours: d.sim_time.hours ?? 0,
          days: d.sim_time.days ?? 0,
          speed: d.sim_time.speed ?? 1,
        })
      }
      addAlert('info', '仿真启动')
    } catch {
      addAlert('error', '仿真启动失败')
    } finally {
      endAction()
    }
  }, [addAlert, beginAction, endAction, online, setStatus, setSimTime])

  const handlePauseResume = useCallback(async () => {
    if (!online || !beginAction('pause')) return
    try {
      const res =
        status === 'running'
          ? await simulationApi.pause()
          : await simulationApi.resume()
      const d = res.data
      setStatus(d.status)
      if (d.sim_time) {
        setSimTime({
          hours: d.sim_time.hours ?? 0,
          days: d.sim_time.days ?? 0,
          speed: d.sim_time.speed ?? 1,
        })
      }
      addAlert(
        status === 'running' ? 'warning' : 'info',
        status === 'running' ? '仿真暂停' : '仿真恢复',
      )
    } catch {
      addAlert('error', '操作失败')
    } finally {
      endAction()
    }
  }, [status, addAlert, beginAction, endAction, online, setStatus, setSimTime])

  const handleStop = useCallback(async () => {
    if (!online || status === 'stopped' || !beginAction('stop')) return
    try {
      await simulationApi.stop()
      setStatus('stopped')
      setSimTime({ hours: 0, days: 0, speed: 1 })
      addAlert('info', '仿真停止')
    } catch {
      addAlert('error', '停止失败')
    } finally {
      endAction()
    }
  }, [addAlert, beginAction, endAction, online, setStatus, setSimTime, status])

  const handleSpeed = useCallback(
    async (speed: number) => {
      if (!online || status === 'finished' || !beginAction('speed')) return
      try {
        await simulationApi.setSpeed(speed)
        setSimTime({ ...simTime, speed })
        addAlert('info', `速度: ${speed}x`)
      } catch {
        addAlert('error', '设置速度失败')
      } finally {
        endAction()
      }
    },
    [simTime, addAlert, beginAction, endAction, online, setSimTime, status],
  )

  if (worldMode === 'live_ais') {
    return (
      <div
        style={{
          position: 'absolute',
          top: 20,
          left: 20,
          zIndex: 10,
          display: 'flex',
          alignItems: 'center',
          gap: 8,
          background:
            'linear-gradient(180deg, rgba(15,31,45,0.92), rgba(7,15,25,0.88))',
          border: '1px solid rgba(115,205,220,0.22)',
          borderRadius: 10,
          padding: '7px 10px',
          boxShadow:
            '0 16px 40px rgba(0,0,0,0.34), inset 0 1px 0 rgba(255,255,255,0.06)',
          backdropFilter: 'blur(16px)',
        }}
      >
        <span
          style={{
            color: '#f4fbff',
            fontSize: 13,
            fontWeight: 700,
            minWidth: 86,
            letterSpacing: 0,
          }}
        >
          AIS 数据源
        </span>
        {AIS_SOURCES.map((source) => (
          <button
            key={source}
            style={{
              ...BTN_STYLE_BASE,
              minWidth: 82,
              background: 'linear-gradient(180deg, rgba(92,210,224,0.24), rgba(53,135,170,0.18))',
              borderColor: 'rgba(101,218,232,0.72)',
              color: '#eaffff',
              cursor: 'default',
              boxShadow: '0 0 16px rgba(70,190,210,0.18)',
            }}
          >
            {source}
          </button>
        ))}
        <button
          disabled
          title="预留更多 AIS 源"
          style={{
            ...BTN_STYLE_BASE,
            minWidth: 34,
            opacity: 0.45,
            cursor: 'not-allowed',
          }}
        >
          +
        </button>
        <span
          style={{
            width: 8,
            height: 8,
            borderRadius: '50%',
            background: online ? '#48d699' : '#888',
            flexShrink: 0,
            boxShadow: online ? '0 0 14px rgba(72,214,153,0.75)' : 'none',
          }}
        />
      </div>
    )
  }

  return (
    <div
      style={{
        position: 'absolute',
        top: 20,
        left: 20,
        zIndex: 10,
        display: 'flex',
        alignItems: 'center',
        gap: 8,
        background:
          'linear-gradient(180deg, rgba(15,31,45,0.92), rgba(7,15,25,0.88))',
        border: '1px solid rgba(115,205,220,0.22)',
        borderRadius: 10,
        padding: '7px 10px',
        boxShadow:
          '0 16px 40px rgba(0,0,0,0.34), inset 0 1px 0 rgba(255,255,255,0.06)',
        backdropFilter: 'blur(16px)',
      }}
    >
      {/* 仿真时间 */}
      <span
        style={{
          color: '#f4fbff',
          fontSize: 13,
          fontWeight: 700,
          minWidth: 110,
          letterSpacing: 0,
        }}
      >
        Day {Math.floor(simTime.days)}{' '}
        {String(Math.floor(simTime.hours % 24)).padStart(2, '0')}:00
      </span>

      {/* 速度按钮 */}
      {SPEEDS.map((s) => (
        <button
          key={s}
          onClick={() => handleSpeed(s)}
          disabled={controlsLocked}
          style={{
            ...BTN_STYLE_BASE,
            background:
              simTime.speed === s
                ? 'linear-gradient(180deg, rgba(92,210,224,0.24), rgba(53,135,170,0.18))'
                : 'rgba(255,255,255,0.025)',
            borderColor:
              simTime.speed === s ? 'rgba(101,218,232,0.72)' : 'rgba(137,200,210,0.16)',
            color: simTime.speed === s ? '#eaffff' : '#7f96a3',
            opacity: controlsLocked ? 0.4 : 1,
            cursor: controlsLocked ? 'not-allowed' : 'pointer',
            boxShadow: simTime.speed === s ? '0 0 16px rgba(70,190,210,0.22)' : 'none',
          }}
        >
          {s}x
        </button>
      ))}

      {/* 启动 / 暂停 */}
      <button
        onClick={status === 'running' || status === 'paused' ? handlePauseResume : handleStart}
        disabled={controlsLocked}
        style={{
          borderRadius: 8,
          width: 32,
          height: 32,
          cursor:
            controlsLocked ? 'not-allowed' : 'pointer',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          opacity: controlsLocked ? 0.3 : 1,
          background:
            status === 'running'
              ? 'rgba(232,180,74,0.16)'
              : 'rgba(72,214,153,0.15)',
          border: `1px solid ${
            status === 'running'
              ? 'rgba(232,180,74,0.42)'
              : 'rgba(72,214,153,0.42)'
          }`,
          color: status === 'running' ? '#e8b44a' : '#48d699',
        }}
      >
        {status === 'running' ? (
          <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor">
            <rect x="6" y="4" width="4" height="16" rx="1" />
            <rect x="14" y="4" width="4" height="16" rx="1" />
          </svg>
        ) : (
          <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor">
            <polygon points="5,3 19,12 5,21" />
          </svg>
        )}
      </button>

      {/* 停止 */}
      <button
        onClick={handleStop}
        disabled={controlsLocked || status === 'stopped'}
        style={{
          borderRadius: 8,
          width: 32,
          height: 32,
          cursor: controlsLocked || status === 'stopped' ? 'not-allowed' : 'pointer',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          opacity: controlsLocked || status === 'stopped' ? 0.3 : 1,
          background:
            status === 'running' || status === 'paused'
              ? 'rgba(239,92,97,0.14)'
              : 'transparent',
          border: `1px solid ${
            status === 'running' || status === 'paused'
              ? 'rgba(239,92,97,0.42)'
              : 'rgba(255,255,255,0.08)'
          }`,
          color: '#ef5c61',
        }}
      >
        <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor">
          <rect x="4" y="4" width="16" height="16" rx="2" />
        </svg>
      </button>

      {/* 状态指示点 */}
      <span
        style={{
          width: 8,
          height: 8,
          borderRadius: '50%',
          background: !online
            ? '#888'
            : status === 'running'
              ? '#48d699'
              : status === 'paused'
                ? '#e8b44a'
                : '#ef5c61',
          flexShrink: 0,
          boxShadow: online && status === 'running' ? '0 0 14px rgba(72,214,153,0.75)' : 'none',
        }}
      />
    </div>
  )
}
