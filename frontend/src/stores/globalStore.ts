import { create } from 'zustand'
import type { RightTab, SimEvent, OptimizationResult, MLPrediction, AnalysisWorld } from '../types'

interface GlobalStore {
  // ---- UI 状态 ----
  /** 右侧门户面板当前 tab */
  activeRightTab: RightTab
  /** 右侧面板是否展开 */
  rightPanelOpen: boolean

  // ---- 事件 ----
  simEvents: SimEvent[]
  eventPage: number

  // ---- 优化 & ML 结果 ----
  optimizationResults: OptimizationResult[]
  mlPredictions: MLPrediction[]
  analysisWorld: AnalysisWorld
  analysisLoading: boolean

  // ---- 全局统计 ----
  globalStats: Record<string, any>

  // ---- 多语言 / 单位 ----
  unitSystem: 'metric' | 'imperial'

  // ---- Actions ----
  setActiveRightTab: (tab: RightTab) => void
  toggleRightPanel: () => void
  setRightPanelOpen: (v: boolean) => void

  addSimEvent: (e: SimEvent) => void
  clearSimEvents: () => void
  setEventPage: (page: number) => void

  setOptimizationResults: (r: OptimizationResult[]) => void
  addOptimizationResult: (r: OptimizationResult) => void
  setMLPredictions: (p: MLPrediction[]) => void
  addMLPrediction: (p: MLPrediction) => void
  setAnalysisWorld: (w: AnalysisWorld) => void
  setAnalysisLoading: (v: boolean) => void

  toggleUnitSystem: () => void
}

export const useGlobalStore = create<GlobalStore>((set) => ({
  activeRightTab: 'dashboard',
  rightPanelOpen: true,

  simEvents: [],
  eventPage: 0,

  optimizationResults: [],
  mlPredictions: [],
  analysisWorld: {},
  analysisLoading: false,

  globalStats: {},

  unitSystem: 'metric',

  setActiveRightTab: (activeRightTab) => set({ activeRightTab }),
  toggleRightPanel: () => set((s) => ({ rightPanelOpen: !s.rightPanelOpen })),
  setRightPanelOpen: (rightPanelOpen) => set({ rightPanelOpen }),

  addSimEvent: (e) =>
    set((s) => ({ simEvents: [...s.simEvents.slice(-99), e] })),
  clearSimEvents: () => set({ simEvents: [] }),
  setEventPage: (eventPage) => set({ eventPage }),

  setOptimizationResults: (optimizationResults) => set({ optimizationResults }),
  addOptimizationResult: (r) =>
    set((s) => ({
      optimizationResults: [...s.optimizationResults, r],
    })),
  setMLPredictions: (mlPredictions) => set({ mlPredictions }),
  addMLPrediction: (p) =>
    set((s) => ({
      mlPredictions: [...s.mlPredictions, p],
    })),
  setAnalysisWorld: (analysisWorld) => set({ analysisWorld }),
  setAnalysisLoading: (analysisLoading) => set({ analysisLoading }),

  toggleUnitSystem: () =>
    set((s) => ({
      unitSystem: s.unitSystem === 'metric' ? 'imperial' : 'metric',
    })),
}))
