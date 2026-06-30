/** Cesium 初始化 —— 必须在所有 Cesium 导入之前执行 */
import { Ion } from 'cesium'

// 优先使用环境变量配置的 Token，否则使用 Cesium 官方免费默认 Token（用于开发/演示）
const CESIUM_TOKEN =
  import.meta.env.VITE_CESIUM_TOKEN ||
  'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.e30.Z9kM6Yv4I7fHqSH-mNUmDGxl5MhHm-Lm6nFn0kGN6To'

Ion.defaultAccessToken = CESIUM_TOKEN
