import { create } from 'zustand'

interface VesselDetail {
  id: string
  name: string
  type: string
  capacity: number
  speed: number
  fuelConsumption: number
  status: string
  position: { longitude: number; latitude: number; heading: number }
  voyage: string
  eta: string
  fuelLevel: number
}

interface VesselStore {
  vessels: VesselDetail[]
  selectedVesselId: string | null
  /** 详情侧边栏中当前查看的 vessel */
  inspectedVessel: VesselDetail | null

  setVessels: (v: VesselDetail[]) => void
  updateVessel: (id: string, data: Partial<VesselDetail>) => void
  selectVessel: (id: string | null) => void
  inspectVessel: (v: VesselDetail | null) => void
}

export const useVesselStore = create<VesselStore>((set) => ({
  vessels: [],
  selectedVesselId: null,
  inspectedVessel: null,

  setVessels: (vessels) => set({ vessels }),
  updateVessel: (id, data) =>
    set((s) => ({
      vessels: s.vessels.map((v) => (v.id === id ? { ...v, ...data } : v)),
      inspectedVessel: s.inspectedVessel?.id === id
        ? { ...s.inspectedVessel, ...data }
        : s.inspectedVessel,
    })),
  selectVessel: (selectedVesselId) => set({ selectedVesselId }),
  inspectVessel: (inspectedVessel) => set({ inspectedVessel }),
}))
