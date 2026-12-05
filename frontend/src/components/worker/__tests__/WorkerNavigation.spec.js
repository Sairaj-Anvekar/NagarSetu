import { afterEach, describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createRouter, createWebHistory } from 'vue-router'
import WorkerTabBar from '../WorkerTabBar.vue'
import WorkerBackLink from '../WorkerBackLink.vue'

let router
const wrappers = []
const Stub = { template: '<div />' }

async function setup(path = '/worker') {
  window.history.replaceState(null, '', '/')
  router = createRouter({
    history: createWebHistory(),
    routes: [
      { path: '/', component: Stub },
      { path: '/outside', component: Stub },
      { path: '/worker', name: 'worker', component: Stub },
      { path: '/worker/history', name: 'worker-history', component: Stub },
      { path: '/worker/account', name: 'worker-account', component: Stub },
      { path: '/worker/tasks/:id', name: 'worker-task-detail', component: Stub },
    ],
  })
  await router.push('/outside')
  await router.push(path)
}

function render(component) {
  const wrapper = mount(component, { global: { plugins: [router] } })
  wrappers.push(wrapper)
  return wrapper
}

function navigationDone() {
  return new Promise((resolve) => {
    const remove = router.afterEach(() => { remove(); resolve() })
  })
}

afterEach(() => {
  wrappers.splice(0).forEach((wrapper) => wrapper.unmount())
  router?.options.history.destroy()
  window.history.replaceState(null, '', '/')
})

describe('worker browser history', () => {
  it('does not stack tabs and Back leaves the worker app after repeated switches', async () => {
    await setup()
    const wrapper = render(WorkerTabBar)
    const position = window.history.state.position
    for (const path of ['/worker/history', '/worker/account', '/worker', '/worker/history', '/worker']) {
      await wrapper.get(`a[href="${path}"]`).trigger('click')
      await flushPromises()
      expect(router.currentRoute.value.path).toBe(path)
      expect(window.history.state.position).toBe(position)
    }
    const done = navigationDone()
    router.back()
    await done
    expect(router.currentRoute.value.path).toBe('/outside')
  })

  it('returns to the existing task list without stacking repeated task visits', async () => {
    await setup()
    const wrapper = render(WorkerBackLink)
    const position = window.history.state.position
    for (const id of ['one', 'two', 'three']) {
      await router.push(`/worker/tasks/${id}`)
      const done = navigationDone()
      await wrapper.get('a').trigger('click')
      await done
      expect(router.currentRoute.value.path).toBe('/worker')
      expect(window.history.state.position).toBe(position)
    }
    const done = navigationDone()
    router.back()
    await done
    expect(router.currentRoute.value.path).toBe('/outside')
  })

  it('replaces a directly opened task instead of returning to an unrelated page', async () => {
    await setup('/worker/tasks/direct')
    const wrapper = render(WorkerBackLink)
    const position = window.history.state.position
    await wrapper.get('a').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/worker')
    expect(window.history.state.position).toBe(position)
  })

  it('preserves modified clicks without navigating the current page', async () => {
    await setup('/worker/tasks/direct')
    const wrapper = render(WorkerBackLink)
    // Suppress jsdom's unimplemented new-document navigation after the app handler.
    wrapper.get('a').element.addEventListener('click', (event) => event.preventDefault())
    await wrapper.get('a').trigger('click', { ctrlKey: true })
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/worker/tasks/direct')
  })
})
