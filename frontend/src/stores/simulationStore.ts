import { create } from 'zustand'
import type { SimState } from '../types'

interface SimulationStore extends SimState {
  /** 后端是否在线 */
  online: boolean

  setOnline: (v: boolean) => void
  setStatus: (status: SimState['status']) => void
  setSimTime: (simTime: SimState['simTime']) => void
  setBackendAvailable: (v: boolean) => void
  reset: () => void
}

const initialState: SimState = {
  status: 'stopped',
  simTime: { hours: 0, days: 0, speed: 1 },
  backendAvailable: false,
}

export const useSimulationStore = create<SimulationStore>((set) => ({
  ...initialState,
  online: false,

  setOnline: (online) => set({ online }),
  setStatus: (status) => set({ status }),
  setSimTime: (simTime) => set({ simTime }),
  setBackendAvailable: (backendAvailable) => set({ backendAvailable }),
  reset: () => set({ ...initialState, online: false }),
}))
