<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import http from '../../api/http'
import { getErrorMessage } from '../../utils/apiError'

const props = defineProps({ complaint: { type: Object, required: true } })
const emit = defineEmits(['updated', 'editing'])
const opened = ref(false)
const workers = ref([])
const selected = ref('')
const loading = ref(false)
const saving = ref(false)
const error = ref('')
const currentId = computed(() => props.complaint.assigned_worker?.id ?? null)
let mounted = true
let controller
onBeforeUnmount(() => { mounted = false; controller?.abort() })

async function open() {
  opened.value = true
  emit('editing', true)
  loading.value = true
  error.value = ''
  selected.value = ''
  controller?.abort()
  controller = new AbortController()
  try {
    const { data } = await http.get(
      `/admin/complaints/${encodeURIComponent(props.complaint.id)}/eligible-workers`,
      { signal: controller.signal },
    )
    if (mounted) workers.value = data
  } catch (err) {
    if (mounted && err.code !== 'ERR_CANCELED') error.value = getErrorMessage(err)
  } finally {
    if (mounted) loading.value = false
  }
}
function close() {
  opened.value = false
  emit('editing', false)
}
async function save() {
  if (saving.value || !selected.value) return
  saving.value = true
  error.value = ''
  try {
    const { data } = await http.patch(
      `/admin/complaints/${encodeURIComponent(props.complaint.id)}/assignment`,
      { worker_id: Number(selected.value), expected_worker_id: currentId.value ? Number(currentId.value) : null },
    )
    if (!mounted) return
    emit('updated', data)
    close()
  } catch (err) {
    if (mounted) error.value = getErrorMessage(err)
  } finally {
    if (mounted) saving.value = false
  }
}
</script>

<template>
  <section v-if="complaint.status === 'Submitted'" class="mb-4">
    <button v-if="!opened" class="btn btn-outline-primary w-100" @click="open">
      {{ currentId ? 'Change assigned worker' : 'Assign worker' }}
    </button>
    <form v-else class="border rounded p-3 bg-white" @submit.prevent="save">
      <label for="assignment-worker" class="form-label">Eligible workers</label>
      <p class="small text-secondary">Active workers in this department and zone, ordered by workload.</p>
      <p v-if="loading" role="status">Loading workers…</p>
      <select v-else id="assignment-worker" v-model="selected" class="form-select" :disabled="saving">
        <option value="">Select a worker</option>
        <option v-for="worker in workers" :key="worker.id" :value="String(worker.id)"
          :disabled="String(worker.id) === String(currentId)">
          {{ worker.name }} — {{ worker.active_tasks }} active tasks{{ String(worker.id) === String(currentId) ? ' (current)' : '' }}
        </option>
      </select>
      <p v-if="!loading && !error && !workers.length" class="small mt-2">No eligible workers available.</p>
      <p v-if="currentId" class="small mt-2">Saving transfers this task to the selected worker.</p>
      <p v-if="error" class="text-danger mt-2" role="alert">{{ error }}</p>
      <div class="d-flex gap-2 mt-3">
        <button class="btn btn-primary" :disabled="saving || loading || !selected">
          {{ saving ? 'Saving…' : 'Save assignment' }}
        </button>
        <button type="button" class="btn btn-outline-secondary" :disabled="saving" @click="close">Cancel</button>
      </div>
    </form>
  </section>
</template>
