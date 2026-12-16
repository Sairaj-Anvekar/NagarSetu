<script setup>
import { onMounted, ref } from 'vue'
import http from '../../api/http'
import { getInitials } from '../../utils/initials'
import { formatPhone } from '../../utils/formatPhone'
import { getErrorMessage } from '../../utils/apiError'

const props = defineProps({ worker: { type: Object, required: true } })
defineEmits(['close'])
const dialog = ref(null)
const stats = ref(null)
const error = ref('')

async function load() {
  error.value = ''
  try {
    const { data } = await http.get('/workers/' + encodeURIComponent(props.worker.id) + '/details')
    stats.value = data
  } catch (err) {
    error.value = getErrorMessage(err)
  }
}

function rate(count, total) {
  return total ? Math.round((count / total) * 100) + '%' : '—'
}

onMounted(() => {
  dialog.value.showModal()
  load()
})
</script>

<template>
  <dialog ref="dialog" aria-labelledby="worker-title" @close="$emit('close')">
    <header class="d-flex align-items-center gap-3">
      <div class="avatar">
        <img v-if="stats?.photo" :src="stats.photo" alt="" />
        <span v-else>{{ getInitials(worker.name) }}</span>
      </div>
      <div class="flex-grow-1">
        <h2 id="worker-title" class="h5 fw-bold mb-1">{{ worker.name }}</h2>
        <div class="small">{{ worker.department }} · {{ worker.zone }}</div>
        <div class="small text-secondary">{{ formatPhone(worker.phone) }}</div>
      </div>
      <button type="button" aria-label="Close" class="btn-close align-self-start" @click="dialog.close()" />
    </header>
    <div v-if="error" role="alert" class="mt-3">
      {{ error }}
      <button class="btn btn-sm btn-outline-secondary" @click="load">Retry</button>
    </div>
    <p v-else-if="!stats" class="mt-3" role="status">Loading performance…</p>
    <template v-else>
      <dl class="counts">
        <div v-for="key in ['assigned', 'completed', 'pending']" :key="key">
          <dt>{{ key }}</dt>
          <dd>{{ stats[key] }}</dd>
        </div>
      </dl>
      <h3 class="h6 fw-bold">Overall performance</h3>
      <p v-if="!stats.assigned" class="small text-secondary mb-0">No tasks to measure yet.</p>
      <template v-else>
        <dl class="metrics">
          <div><dt>Completion rate</dt><dd>{{ rate(stats.completed, stats.assigned) }}</dd></div>
          <div>
            <dt>Completed on time</dt>
            <dd>
              {{ rate(stats.on_time, stats.completed) }}
              <small v-if="stats.completed">({{ stats.on_time }} of {{ stats.completed }})</small>
            </dd>
          </div>
          <div>
            <dt>Overdue now</dt>
            <dd :class="{ 'text-danger': stats.overdue }">{{ stats.overdue }}</dd>
          </div>
        </dl>
        <p class="small text-secondary mb-0">
          Assigned includes completed and pending tasks. Tasks transferred away are excluded.
        </p>
      </template>
    </template>
  </dialog>
</template>

<style scoped>
dialog {
  width: min(450px, 94vw);
  border: 0;
  border-radius: 20px;
  padding: clamp(16px, 4vw, 26px);
  color: #102638;
  box-shadow: 0 20px 65px #071d3540;
  overflow-wrap: anywhere;
}
dialog::backdrop { background: #081e32a6; }
.avatar {
  display: grid;
  place-items: center;
  flex: 0 0 60px;
  height: 60px;
  border-radius: 50%;
  overflow: hidden;
  background: var(--ns-login-brand-gradient, #096679);
  color: white;
  font-weight: 700;
  font-size: 20px;
}
.avatar img { width: 100%; }
.counts {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  margin: 22px 0;
  padding: 14px 0;
  background: #f0f6f8;
  border-radius: 12px;
  text-align: center;
}
dt { font-weight: 500; font-size: 14px; }
dd { margin: 0; font-weight: 700; }
.counts dt { text-transform: capitalize; font-size: 13px; }
.counts dd { font-size: 24px; color: #096679; }
.metrics div {
  display: flex;
  justify-content: space-between;
  padding: 9px 0;
  border-bottom: 1px solid #e2eaf0;
}
</style>
