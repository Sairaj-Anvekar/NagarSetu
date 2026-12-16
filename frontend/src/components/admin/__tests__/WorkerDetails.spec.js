import { flushPromises, mount } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import http from '../../../api/http'
import WorkerDetails from '../WorkerDetails.vue'

vi.mock('../../../api/http', () => ({ default: { get: vi.fn() } }))

const worker = { id: '12', name: 'Rahul G', department: 'Roads', zone: 'Zone A', phone: '' }

async function open(data) {
  http.get.mockResolvedValueOnce({ data })
  const original = HTMLDialogElement.prototype.showModal
  HTMLDialogElement.prototype.showModal = vi.fn()
  try {
    const wrapper = mount(WorkerDetails, { props: { worker } })
    await flushPromises()
    return wrapper
  } finally {
    HTMLDialogElement.prototype.showModal = original
  }
}

describe('worker details', () => {
  it('shows initials and no rate for an empty workload', async () => {
    const wrapper = await open({ assigned: 0, pending: 0, completed: 0 })
    expect(http.get).toHaveBeenCalledWith('/workers/12/details')
    expect(wrapper.get('.avatar').text()).toBe('RG')
    expect(wrapper.text()).toContain('No tasks')
    expect(wrapper.text()).not.toContain('%')
  })

  it('uses completed tasks as the denominator for on-time work', async () => {
    const wrapper = await open({
      assigned: 5, pending: 3, completed: 2, overdue: 1, on_time: 1, photo: 'photo.jpg',
    })
    expect(wrapper.get('img').attributes('src')).toBe('photo.jpg')
    expect(wrapper.text()).toContain('40%')
    expect(wrapper.text()).toContain('50%')
    expect(wrapper.get('.text-danger').text()).toBe('1')
  })
})
