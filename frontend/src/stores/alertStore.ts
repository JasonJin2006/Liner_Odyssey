import { create } from 'zustand'
import type { Alert } from '../types'

interface AlertStore {
  alerts: Alert[]
  /** 事件面板展开 / 折叠 */
  panelOpen: boolean

  addAlert: (type: Alert['type'], message: string) => void
  clearAlerts: () => void
  togglePanel: () => void
  setPanelOpen: (v: boolean) => void
}

export const useAlertStore = create<AlertStore>((set) => ({
  alerts: (() => {
    const now = new Date()
    const time = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`
    return [{ id: 'init', type: 'info' as const, message: '仿真系统就绪', time }]
  })(),
  panelOpen: false,

  addAlert: (type, message) =>
    set((s) => {
      const now = new Date()
      const time = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`
      const alerts = [...s.alerts.slice(-49), { id: `${Date.now()}`, type, message, time }]
      return { alerts }
    }),

  clearAlerts: () => set({ alerts: [] }),
  togglePanel: () => set((s) => ({ panelOpen: !s.panelOpen })),
  setPanelOpen: (panelOpen) => set({ panelOpen }),
}))
