import { create } from 'zustand'

interface PortDetail {
  id: string
  name: string
  region: string
  position: { longitude: number; latitude: number }
  congestion: number
  berthUtilization: number
  waitingVessels: number
  status: 'active' | 'congested' | 'closed'
}

interface PortStore {
  ports: PortDetail[]
  selectedPortId: string | null
  inspectedPort: PortDetail | null

  setPorts: (p: PortDetail[]) => void
  updatePort: (id: string, data: Partial<PortDetail>) => void
  selectPort: (id: string | null) => void
  inspectPort: (p: PortDetail | null) => void
}

export const usePortStore = create<PortStore>((set) => ({
  ports: [],
  selectedPortId: null,
  inspectedPort: null,

  setPorts: (ports) => set({ ports }),
  updatePort: (id, data) =>
    set((s) => ({
      ports: s.ports.map((p) => (p.id === id ? { ...p, ...data } : p)),
      inspectedPort: s.inspectedPort?.id === id
        ? { ...s.inspectedPort, ...data }
        : s.inspectedPort,
    })),
  selectPort: (selectedPortId) => set({ selectedPortId }),
  inspectPort: (inspectedPort) => set({ inspectedPort }),
}))
