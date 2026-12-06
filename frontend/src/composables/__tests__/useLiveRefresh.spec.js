import { mount } from '@vue/test-utils'
import { afterEach, expect, it, vi } from 'vitest'
import { useLiveRefresh } from '../useLiveRefresh'

afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks() })

it('refreshes on resume and interval, pauses while hidden/offline/busy, and cleans up', () => {
  vi.useFakeTimers()
  const visibility = vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('visible')
  const online = vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(true)
  const refresh = vi.fn()
  let busy = false
  const wrapper = mount({
    setup() { useLiveRefresh(refresh, { busy: () => busy }); return {} },
    template: '<div />',
  })
  vi.advanceTimersByTime(30000)
  expect(refresh).toHaveBeenCalledTimes(1)
  visibility.mockReturnValue('hidden')
  vi.advanceTimersByTime(30000)
  expect(refresh).toHaveBeenCalledTimes(1)
  visibility.mockReturnValue('visible')
  document.dispatchEvent(new Event('visibilitychange'))
  expect(refresh).toHaveBeenCalledTimes(2)
  busy = true
  vi.advanceTimersByTime(30000)
  expect(refresh).toHaveBeenCalledTimes(2)
  busy = false
  online.mockReturnValue(false)
  vi.advanceTimersByTime(30000)
  expect(refresh).toHaveBeenCalledTimes(2)
  online.mockReturnValue(true)
  window.dispatchEvent(new Event('online'))
  expect(refresh).toHaveBeenCalledTimes(3)
  wrapper.unmount()
  vi.advanceTimersByTime(60000)
  window.dispatchEvent(new Event('online'))
  expect(refresh).toHaveBeenCalledTimes(3)
})
