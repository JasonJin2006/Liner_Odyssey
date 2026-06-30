import { useEffect, useMemo, useState } from 'react'
import { optimizationApi, mlApi } from '../../api/client'
import { useAlertStore } from '../../stores/alertStore'
import { useGlobalStore } from '../../stores/globalStore'
import type { MLPrediction, OptimizationResult } from '../../types'

type RunKey = `opt:${string}` | `ml:${string}` | null

const sectionTitle: React.CSSProperties = {
  color: '#dbeafe',
  fontSize: 11,
  textTransform: 'uppercase',
  letterSpacing: 1,
  fontWeight: 700,
}

const mutedText: React.CSSProperties = {
  color: 'rgba(203,213,225,0.64)',
  fontSize: 11,
  lineHeight: 1.45,
}

const buttonStyle: React.CSSProperties = {
  border: '1px solid rgba(125,211,252,0.24)',
  background: 'rgba(14,165,233,0.12)',
  color: '#dff7ff',
  borderRadius: 8,
  padding: '6px 10px',
  minWidth: 58,
  flexShrink: 0,
  whiteSpace: 'nowrap',
  fontSize: 11,
  fontWeight: 700,
  cursor: 'pointer',
}

function formatNumber(value: unknown) {
  if (typeof value !== 'number' || Number.isNaN(value)) return String(value ?? '-')
  if (Math.abs(value) >= 1000) return value.toLocaleString('zh-CN', { maximumFractionDigits: 0 })
  return value.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
}

function displayWorldItem(value: unknown) {
  if (!value) return '-'
  if (typeof value === 'string' || typeof value === 'number') return String(value)
  if (typeof value === 'object') {
    const item = value as Record<string, any>
    const name = item.name ?? item.id ?? item.imo ?? item.code
    const suffix = item.id && item.name ? ` (${item.id})` : item.imo && item.name ? ` (${item.imo})` : ''
    return name ? `${name}${suffix}` : JSON.stringify(item)
  }
  return String(value)
}

function formatScope(scope?: Record<string, any>) {
  if (!scope) return '当前世界模型'
  return Object.entries(scope)
    .filter(([, v]) => v !== undefined && v !== null && v !== '')
    .slice(0, 3)
    .map(([k, v]) => `${k}: ${Array.isArray(v) ? v.length : v}`)
    .join(' / ') || '当前世界模型'
}

function mergeByKey<T>(items: T[], next: T, key: keyof T) {
  const nextValue = next[key]
  const exists = items.some((item) => item[key] === nextValue)
  if (!exists) return [next, ...items]
  return items.map((item) => (item[key] === nextValue ? { ...item, ...next } : item))
}

function mergeList<T>(items: T[], nextItems: T[], key: keyof T) {
  return nextItems.reduce((acc, item) => mergeByKey(acc, item, key), items)
}

function cardStatusColor(status?: string, success?: boolean) {
  if (success === true || status === 'optimal' || status === 'feasible') return '#86efac'
  if (success === false || status === 'failed') return '#fca5a5'
  if (status === 'registered') return '#93c5fd'
  return '#fde68a'
}

export default function AnalysisTab() {
  const {
    optimizationResults,
    mlPredictions,
    analysisWorld,
    analysisLoading,
    setOptimizationResults,
    setMLPredictions,
    setAnalysisWorld,
  } = useGlobalStore()
  const addAlert = useAlertStore((s) => s.addAlert)
  const [lastUpdate, setLastUpdate] = useState<string>('')
  const [runningKey, setRunningKey] = useState<RunKey>(null)
  const [bulkRunning, setBulkRunning] = useState<'opt' | 'ml' | null>(null)

  useEffect(() => {
    if (!analysisLoading && (optimizationResults.length > 0 || mlPredictions.length > 0)) {
      setLastUpdate(new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', second: '2-digit' }))
    }
  }, [analysisLoading, optimizationResults.length, mlPredictions.length])

  const worldStats = useMemo(() => [
    { label: 'Ports', value: analysisWorld.ports ?? '-' },
    { label: 'Routes', value: analysisWorld.routes ?? '-' },
    { label: 'Vessels', value: analysisWorld.vessels ?? '-' },
  ], [analysisWorld])

  const runOptimization = async (problem: string) => {
    setRunningKey(`opt:${problem}`)
    try {
      const res = await optimizationApi.run(problem)
      setOptimizationResults(mergeByKey(optimizationResults, res.data as OptimizationResult, 'problem'))
      if (res.data?.world) setAnalysisWorld(res.data.world)
      addAlert('info', `优化求解完成: ${problem}`)
    } catch (err: any) {
      addAlert('error', err?.response?.data?.detail ?? `优化求解失败: ${problem}`)
    } finally {
      setRunningKey(null)
    }
  }

  const runAllOptimization = async () => {
    setBulkRunning('opt')
    try {
      const res = await optimizationApi.runAll()
      setOptimizationResults(mergeList(optimizationResults, res.data?.results ?? [], 'problem'))
      if (res.data?.world) setAnalysisWorld(res.data.world)
      addAlert('info', `优化求解器批量运行完成: ${res.data?.total ?? 0} 个`)
    } catch (err: any) {
      addAlert('error', err?.response?.data?.detail ?? '优化求解器批量运行失败')
    } finally {
      setBulkRunning(null)
    }
  }

  const runPrediction = async (predictor: string) => {
    setRunningKey(`ml:${predictor}`)
    try {
      const res = await mlApi.run(predictor)
      setMLPredictions(mergeByKey(mlPredictions, res.data as MLPrediction, 'predictor'))
      if (res.data?.world) setAnalysisWorld(res.data.world)
      addAlert('info', `ML 预测完成: ${predictor}`)
    } catch (err: any) {
      addAlert('error', err?.response?.data?.detail ?? `ML 预测失败: ${predictor}`)
    } finally {
      setRunningKey(null)
    }
  }

  const runAllPredictions = async () => {
    setBulkRunning('ml')
    try {
      const res = await mlApi.runAll()
      setMLPredictions(mergeList(mlPredictions, res.data?.predictions ?? [], 'predictor'))
      if (res.data?.world) setAnalysisWorld(res.data.world)
      addAlert('info', `ML 预测器批量运行完成: ${res.data?.total ?? 0} 个`)
    } catch (err: any) {
      addAlert('error', err?.response?.data?.detail ?? 'ML 预测器批量运行失败')
    } finally {
      setBulkRunning(null)
    }
  }

  const disabled = !!runningKey || !!bulkRunning

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div
        style={{
          border: '1px solid rgba(125,211,252,0.18)',
          background: 'linear-gradient(135deg, rgba(8,47,73,0.62), rgba(15,23,42,0.72))',
          borderRadius: 8,
          padding: 12,
          boxShadow: 'inset 0 1px 0 rgba(255,255,255,0.05)',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', gap: 10, alignItems: 'center' }}>
          <div>
            <div style={sectionTitle}>World Model</div>
            <div style={{ ...mutedText, marginTop: 4 }}>
              同一份港口、航线、船舶和统计样本被注入到多个优化问题与预测器。
            </div>
          </div>
          {lastUpdate && <div style={{ color: 'rgba(148,163,184,0.78)', fontSize: 10 }}>更新 {lastUpdate}</div>}
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 8, marginTop: 10 }}>
          {worldStats.map((item) => (
            <div key={item.label} style={{ borderTop: '1px solid rgba(148,163,184,0.16)', paddingTop: 8 }}>
              <div style={{ color: '#f8fafc', fontSize: 18, fontWeight: 800 }}>{item.value}</div>
              <div style={{ color: 'rgba(203,213,225,0.58)', fontSize: 10 }}>{item.label}</div>
            </div>
          ))}
        </div>
        <div style={{ ...mutedText, marginTop: 10 }}>
          主航线: {displayWorldItem(analysisWorld.primary_route)} / 主船舶: {displayWorldItem(analysisWorld.primary_vessel)}
        </div>
      </div>

      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <span style={sectionTitle}>优化求解器</span>
        <button
          style={{ ...buttonStyle, opacity: disabled ? 0.55 : 1 }}
          disabled={disabled}
          onClick={runAllOptimization}
        >
          {bulkRunning === 'opt' ? '运行中...' : '全部运行'}
        </button>
      </div>

      {analysisLoading && (
        <div style={{ color: 'rgba(203,213,225,0.62)', fontSize: 12, textAlign: 'center', padding: 12 }}>
          加载分析模型...
        </div>
      )}

      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {optimizationResults.map((r) => {
          const key = `opt:${r.problem}` as const
          const objective = typeof r.objective === 'number' ? formatNumber(r.objective) : r.objective
          return (
            <div
              key={r.problem}
              style={{
                background: 'rgba(15,23,42,0.58)',
                border: '1px solid rgba(125,211,252,0.14)',
                borderRadius: 8,
                padding: 10,
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, alignItems: 'flex-start' }}>
                <div style={{ minWidth: 0 }}>
                  <div style={{ color: '#e0f2fe', fontSize: 12, fontWeight: 800 }}>{r.problem}</div>
                  <div style={{ ...mutedText, marginTop: 3 }}>{r.description || r.objective_description || '已接入世界模型'}</div>
                </div>
                <span style={{ color: cardStatusColor(r.status, r.success), fontSize: 10, fontWeight: 800 }}>
                  {r.success === true ? 'success' : r.status}
                </span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, alignItems: 'center', marginTop: 8 }}>
                <div style={mutedText}>
                  目标: <span style={{ color: '#f8fafc' }}>{objective || '-'}</span>
                  <br />
                  范围: {formatScope(r.world_scope)}
                </div>
                <button
                  style={{ ...buttonStyle, opacity: disabled ? 0.55 : 1 }}
                  disabled={disabled}
                  onClick={() => runOptimization(r.problem)}
                >
                  {runningKey === key ? '求解中...' : '运行'}
                </button>
              </div>
              {r.message && <div style={{ ...mutedText, color: r.success === false ? '#fca5a5' : '#a7f3d0', marginTop: 7 }}>{r.message}</div>}
            </div>
          )
        })}
      </div>

      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 4 }}>
        <span style={sectionTitle}>ML 预测</span>
        <button
          style={{ ...buttonStyle, background: 'rgba(168,85,247,0.13)', borderColor: 'rgba(216,180,254,0.24)', opacity: disabled ? 0.55 : 1 }}
          disabled={disabled}
          onClick={runAllPredictions}
        >
          {bulkRunning === 'ml' ? '运行中...' : '全部运行'}
        </button>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {mlPredictions.map((p) => {
          const key = `ml:${p.predictor}` as const
          const hasPredictions = p.predictions && Object.keys(p.predictions).length > 0
          return (
            <div
              key={p.predictor}
              style={{
                background: 'rgba(15,23,42,0.58)',
                border: '1px solid rgba(216,180,254,0.14)',
                borderRadius: 8,
                padding: 10,
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, alignItems: 'flex-start' }}>
                <div style={{ minWidth: 0 }}>
                  <div style={{ color: '#f3e8ff', fontSize: 12, fontWeight: 800 }}>{p.predictor}</div>
                  <div style={{ ...mutedText, marginTop: 3 }}>{p.description || p.task || '已接入世界模型'}</div>
                </div>
                <span style={{ color: p.success === false ? '#fca5a5' : '#c4b5fd', fontSize: 10, fontWeight: 800 }}>
                  {(p.confidence * 100).toFixed(0)}%
                </span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, alignItems: 'center', marginTop: 8 }}>
                <div style={mutedText}>
                  预测: <span style={{ color: '#f8fafc' }}>{formatNumber(p.prediction)}</span>
                  {hasPredictions && (
                    <>
                      <br />
                      输出: {Object.keys(p.predictions ?? {}).slice(0, 2).join(' / ')}
                    </>
                  )}
                  <br />
                  范围: {formatScope(p.world_scope)}
                </div>
                <button
                  style={{ ...buttonStyle, background: 'rgba(168,85,247,0.13)', borderColor: 'rgba(216,180,254,0.24)', opacity: disabled ? 0.55 : 1 }}
                  disabled={disabled}
                  onClick={() => runPrediction(p.predictor)}
                >
                  {runningKey === key ? '预测中...' : '运行'}
                </button>
              </div>
              {p.message && <div style={{ ...mutedText, color: p.success === false ? '#fca5a5' : '#ddd6fe', marginTop: 7 }}>{p.message}</div>}
            </div>
          )
        })}
      </div>
    </div>
  )
}
