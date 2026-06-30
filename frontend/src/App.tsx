import CesiumView from './components/Cesium/CesiumView'
import { TimelineBar, LeftPanel, PortalPanel } from './components/Layout'
import DashboardTab from './components/Dashboard/DashboardTab'
import EventTab from './components/EventPanel/EventTab'
import AnalysisTab from './components/AnalysisHub/AnalysisTab'
import DetailsTab from './components/DetailsHub/DetailsTab'
import DataFetcher from './components/DataFetcher'
import { useGlobalStore } from './stores/globalStore'

export default function App() {
  const activeRightTab = useGlobalStore((s) => s.activeRightTab)

  const renderTabContent = () => {
    switch (activeRightTab) {
      case 'dashboard':
        return <DashboardTab />
      case 'events':
        return <EventTab />
      case 'analysis':
        return <AnalysisTab />
      case 'details':
        return <DetailsTab />
    }
  }

  return (
    <div
      style={{
        width: '100%',
        height: '100%',
        position: 'relative',
        background:
          'linear-gradient(135deg, rgba(3,8,17,0.55), rgba(7,20,31,0.22))',
      }}
    >
      {/* 数据层 — 不渲染 UI */}
      <DataFetcher />

      {/* Layer 1: 3D Earth */}
      <CesiumView />

      {/* Layer 2: 覆盖层 — 时间轴 + 控制按钮 */}
      <TimelineBar />

      {/* Layer 3: 左侧系统事件面板 */}
      <LeftPanel />

      {/* Layer 4: 右侧门户面板 */}
      <PortalPanel>{renderTabContent()}</PortalPanel>
    </div>
  )
}
