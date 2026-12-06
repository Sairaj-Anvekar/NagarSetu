import { inject, nextTick, onBeforeUnmount } from 'vue'
import { onBeforeRouteLeave, matchedRouteKey } from 'vue-router'

export function useListScroll() {
  const routeRecord = inject(matchedRouteKey, null)
  let restored = false
  let frame
  let active = true
  onBeforeUnmount(() => {
    active = false
    cancelAnimationFrame(frame)
  })
  if (routeRecord?.value) {
    onBeforeRouteLeave(() => {
      window.history.replaceState(
        { ...window.history.state, listScrollY: window.scrollY }, '',
      )
    })
  }
  return async function restoreScroll() {
    if (restored) return
    restored = true
    await nextTick()
    if (!active) return
    const saved = window.history.state?.listScrollY
    if (typeof saved !== 'number' && !routeRecord?.value) return
    // RouterView may still be committing its DOM when the API resolves from cache.
    frame = requestAnimationFrame(() => window.scrollTo({ top: saved ?? 0, behavior: 'instant' }))
  }
}
