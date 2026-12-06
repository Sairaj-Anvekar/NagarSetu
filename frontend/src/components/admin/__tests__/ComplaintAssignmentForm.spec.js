import { mount, flushPromises } from '@vue/test-utils'
import { expect, it, vi } from 'vitest'
import ComplaintAssignmentForm from '../ComplaintAssignmentForm.vue'
import http from '../../../api/http'

vi.mock('../../../api/http', () => ({ default: { get: vi.fn(), patch: vi.fn() } }))

it('shows workloads and prevents duplicate assignment saves', async () => {
  http.get.mockResolvedValue({ data: [{ id: 2, name: 'Worker B', active_tasks: 3 }] })
  let finish
  http.patch.mockImplementation(() => new Promise(resolve => { finish = resolve }))
  const wrapper = mount(ComplaintAssignmentForm, {
    props: { complaint: { id: 'c1', status: 'Submitted', assigned_worker: { id: '1' } } },
  })
  await wrapper.get('button').trigger('click')
  await flushPromises()
  expect(wrapper.text()).toContain('Worker B — 3 active tasks')
  await wrapper.get('select').setValue('2')
  await wrapper.get('form').trigger('submit')
  await wrapper.get('form').trigger('submit')
  expect(http.patch).toHaveBeenCalledTimes(1)
  expect(http.patch).toHaveBeenCalledWith('/admin/complaints/c1/assignment', {
    worker_id: 2, expected_worker_id: 1,
  })
  finish({ data: { id: 'c1', status: 'Submitted', assigned_worker: { id: '2' } } })
  await flushPromises()
  expect(wrapper.emitted('updated')).toHaveLength(1)
  wrapper.unmount()
})

it.each(['Completed', 'In-Progress'])('hides assignment controls for %s', (status) => {
  const wrapper = mount(ComplaintAssignmentForm, { props: { complaint: { id: 'c1', status } } })
  expect(wrapper.find('button').exists()).toBe(false)
  wrapper.unmount()
})
