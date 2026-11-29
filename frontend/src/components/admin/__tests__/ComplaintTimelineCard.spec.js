import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import ComplaintTimelineCard from '../ComplaintTimelineCard.vue'

describe('ComplaintTimelineCard', () => {
  const baseComplaint = {
    id: 'c1',
    status: 'In-Progress',
    created_at: '2026-11-14T09:00:00Z',
    logs: [
      {
        event_type: 'created',
        actor_type: 'citizen',
        created_at: '2026-11-14T09:00:00Z',
      },
      {
        event_type: 'assigned',
        actor_type: 'admin',
        created_at: '2026-11-14T10:00:00Z',
      },
      {
        event_type: 'started',
        actor_type: 'worker',
        created_at: '2026-11-14T11:00:00Z',
      },
    ],
  }

  it('renders all 3 steps with proper progression', () => {
    const wrapper = mount(ComplaintTimelineCard, {
      props: { complaint: baseComplaint },
    })

    const steps = wrapper.findAll('.ns-stepper-step')
    expect(steps).toHaveLength(3)

    // In-Progress status: Submitted is done, In-Progress is current, Completed is future
    expect(steps[0].classes()).toContain('ns-stepper-step--done')
    expect(steps[0].find('.ns-check-icon').exists()).toBe(true)

    expect(steps[1].classes()).toContain('ns-stepper-step--current')
    expect(steps[1].find('.ns-current-indicator').exists()).toBe(true)

    expect(steps[2].classes()).toContain('ns-stepper-step--future')
  })

  it('renders step timestamps and textual state labels so meaning is not by colour alone', () => {
    const wrapper = mount(ComplaintTimelineCard, {
      props: { complaint: baseComplaint },
    })

    expect(wrapper.text()).toContain('Submitted')
    expect(wrapper.text()).toContain('In-Progress')
    expect(wrapper.text()).toContain('Completed')

    expect(wrapper.text()).toContain('Done')
    expect(wrapper.text()).toContain('In progress')
    expect(wrapper.text()).toContain('Pending')
  })

  it('renders chronological status history entries when logs exist', () => {
    const wrapper = mount(ComplaintTimelineCard, {
      props: { complaint: baseComplaint },
    })

    expect(wrapper.text()).toContain('Status history')
    const listItems = wrapper.findAll('.timeline-list li')
    expect(listItems).toHaveLength(3)

    expect(listItems[0].text()).toContain('Submitted')
    expect(listItems[0].text()).toContain('by Citizen')

    expect(listItems[1].text()).toContain('Assigned')
    expect(listItems[1].text()).toContain('by Administrator')

    expect(listItems[2].text()).toContain('Work started')
    expect(listItems[2].text()).toContain('by Worker')
  })

  it('omits timeline-list when logs array is empty', () => {
    const wrapper = mount(ComplaintTimelineCard, {
      props: {
        complaint: {
          ...baseComplaint,
          logs: [],
        },
      },
    })

    expect(wrapper.find('.timeline-list').exists()).toBe(false)
  })

  it('renders uppercase event types with proper human labels', () => {
    const uppercaseComplaint = {
      ...baseComplaint,
      logs: [
        {
          event_type: 'CREATED',
          actor_type: 'CITIZEN',
          created_at: '2026-11-14T09:00:00Z',
          details: { category: 'Garbage Dump', tracking_code: 'SAN-1' },
        },
        {
          event_type: 'CLASSIFIED',
          actor_type: 'SYSTEM',
          created_at: '2026-11-14T09:05:00Z',
          details: { confidence: 0.94, source: 'ai' },
        },
        {
          event_type: 'CONFIRMED',
          actor_type: 'ADMIN',
          created_at: '2026-11-14T09:30:00Z',
          details: { category: 'Garbage Dump' },
        },
        {
          event_type: 'ASSIGNED',
          actor_type: 'ADMIN',
          created_at: '2026-11-14T10:00:00Z',
          details: { worker_id: 101, zone_id: 'z1' },
        },
        {
          event_type: 'STARTED',
          actor_type: 'WORKER',
          created_at: '2026-11-14T11:00:00Z',
          details: { worker_id: '101' },
        },
        {
          event_type: 'COMPLETED',
          actor_type: 'WORKER',
          created_at: '2026-11-14T12:00:00Z',
          details: { worker_id: 101 },
        },
      ],
    }

    const wrapper = mount(ComplaintTimelineCard, {
      props: { complaint: uppercaseComplaint },
    })

    const items = wrapper.findAll('.timeline-list li')
    expect(items).toHaveLength(6)

    expect(items[0].text()).toContain('Complaint Submitted')
    expect(items[0].text()).toContain('by Citizen')

    expect(items[1].text()).toContain('Category predicted by AI (94%)')
    expect(items[1].text()).toContain('by System')

    expect(items[2].text()).toContain('Category confirmed')
    expect(items[2].text()).toContain('by Administrator')

    expect(items[3].text()).toContain('Assigned to a worker')
    expect(items[3].text()).toContain('by Administrator')

    expect(items[4].text()).toContain('Work started')
    expect(items[4].text()).toContain('by Worker')

    expect(items[5].text()).toContain('Marked completed')
    expect(items[5].text()).toContain('by Worker')
  })

  it('renders CLASSIFIED without confidence when confidence is missing or not a number', () => {
    const classifiedComplaint = {
      ...baseComplaint,
      logs: [
        {
          event_type: 'CLASSIFIED',
          created_at: '2026-11-14T09:05:00Z',
          details: { source: 'rule' },
        },
        {
          event_type: 'CLASSIFIED',
          created_at: '2026-11-14T09:06:00Z',
          details: null,
        },
      ],
    }

    const wrapper = mount(ComplaintTimelineCard, {
      props: { complaint: classifiedComplaint },
    })

    const items = wrapper.findAll('.timeline-list li')
    expect(items[0].text()).toContain('Category predicted by AI')
    expect(items[0].text()).not.toContain('%')
    expect(items[1].text()).toContain('Category predicted by AI')
  })

  it('renders DEFERRED with worker_deactivated message and generic message otherwise', () => {
    const deferredComplaint = {
      ...baseComplaint,
      logs: [
        {
          event_type: 'DEFERRED',
          actor_type: 'admin',
          created_at: '2026-11-14T10:00:00Z',
          details: { reason: 'worker_deactivated', worker_id: 102 },
        },
        {
          event_type: 'DEFERRED',
          actor_type: 'worker',
          created_at: '2026-11-14T11:00:00Z',
          details: { reason: 'bad_weather' },
        },
        {
          event_type: 'deferred',
          created_at: '2026-11-14T12:00:00Z',
          details: null,
        },
      ],
    }

    const wrapper = mount(ComplaintTimelineCard, {
      props: { complaint: deferredComplaint },
    })

    const items = wrapper.findAll('.timeline-list li')
    expect(items[0].text()).toContain('Worker was deactivated; task will be reassigned')
    expect(items[1].text()).toContain('Task Deferred')
    expect(items[2].text()).toContain('Task Deferred')
  })

  it('renders unknown event types with humanised labels and handles null/undefined safely', () => {
    const unknownEventsComplaint = {
      ...baseComplaint,
      logs: [
        {
          event_type: 'ESCALATED_TO_OFFICER',
          created_at: '2026-11-14T10:00:00Z',
        },
        {
          event_type: 'site_inspected',
          created_at: '2026-11-14T11:00:00Z',
        },
        {
          event_type: null,
          created_at: '2026-11-14T12:00:00Z',
        },
      ],
    }

    const wrapper = mount(ComplaintTimelineCard, {
      props: { complaint: unknownEventsComplaint },
    })

    const items = wrapper.findAll('.timeline-list li')
    expect(items[0].text()).toContain('Escalated to officer')
    expect(items[1].text()).toContain('Site inspected')
    expect(items[2].text()).toContain('Event')
    expect(wrapper.text()).not.toContain('undefined')
    expect(wrapper.text()).not.toContain('[object Object]')
  })
})
