import { onBeforeUnmount, onMounted } from 'vue'

// Refresh data only while visible and online; callers retain their existing content.
export function useLiveRefresh(refresh, { busy = () => false, interval = 30000 } = {}) {
  let timer
  let lastRefresh = 0
  function run() {
    if (document.visibilityState === 'hidden' || !navigator.onLine || busy()) return
    if (Date.now() - lastRefresh < 1000) return
    lastRefresh = Date.now()
    Promise.resolve(refresh()).catch(() => {})
  }
  onMounted(() => {
    timer = window.setInterval(run, interval)
    document.addEventListener('visibilitychange', run)
    window.addEventListener('online', run)
  })
  onBeforeUnmount(() => {
    window.clearInterval(timer)
    document.removeEventListener('visibilitychange', run)
    window.removeEventListener('online', run)
  })
}
