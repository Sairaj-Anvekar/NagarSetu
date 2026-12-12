import http from './http'

/**
 * Fetch assigned grievance tasks for the currently authenticated worker.
 *
 * @returns {Promise<{ items: Array<object>, total: number, page: number, page_size: number }>}
 */
export async function fetchMyTasks() {
  const { data } = await http.get('/workers/me/tasks')

  if (!data || typeof data !== 'object' || !Array.isArray(data.items)) {
    throw new Error('Unexpected response from the server')
  }

  const items = new Map(data.items.map(item => [item.id, item]))
  let total = data.total ?? data.items.length
  const pageSize = data.page_size || data.items.length
  for (let page = 2; pageSize > 0 && (page - 1) * pageSize < total; page++) {
    const { data: next } = await http.get('/workers/me/tasks', {
      params: { page, page_size: pageSize },
    })
    if (!next || !Array.isArray(next.items)) {
      throw new Error('Unexpected response from the server')
    }
    total = next.total ?? total
    for (const item of next.items) items.set(item.id, item)
    if (next.items.length === 0) break
  }
  return {
    items: [...items.values()],
    total,
    page: data.page ?? 1,
    page_size: data.page_size ?? data.items.length
  }
}

/**
 * Fetch completed grievance history for the currently authenticated worker.
 *
 * @param {{ page?: number, pageSize?: number }} [options]
 * @returns {Promise<{ items: Array<object>, total: number, page: number, pageSize: number }>}
 */
export async function fetchMyHistory({ page, pageSize } = {}) {
  const params = {}
  if (page !== undefined) {
    params.page = page
  }
  if (pageSize !== undefined) {
    params.page_size = pageSize
  }

  const { data } = await http.get('/workers/me/history', { params })

  if (!data || typeof data !== 'object' || !Array.isArray(data.items)) {
    throw new Error('Unexpected response from the server')
  }

  return {
    items: data.items,
    total: data.total ?? data.items.length,
    page: data.page ?? page ?? 1,
    pageSize: data.page_size ?? pageSize ?? data.items.length
  }
}
