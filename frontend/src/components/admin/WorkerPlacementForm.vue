<script setup>
import { ref } from 'vue'
import { fetchDepartments, fetchZones } from '../../api/referenceApi'
import http from '../../api/http'
import { getErrorMessage } from '../../utils/apiError'

const props = defineProps({ worker: { type: Object, required: true } })
const emit = defineEmits(['saved'])
const opened = ref(false)
const busy = ref(false)
const departments = ref([])
const zones = ref([])
const department = ref('')
const zone = ref('')
const error = ref('')
async function open() {
  opened.value = true
  busy.value = true
  error.value = ''
  try {
    [departments.value, zones.value] = await Promise.all([fetchDepartments(), fetchZones()])
    department.value = departments.value.find(d => d.name === props.worker.department)?.id || ''
    zone.value = zones.value.find(z => z.name === props.worker.zone)?.id || ''
  } catch (err) { error.value = getErrorMessage(err) }
  finally { busy.value = false }
}
async function save() {
  if (busy.value || !department.value || !zone.value) return
  busy.value = true
  error.value = ''
  try {
    await http.patch(`/workers/${encodeURIComponent(props.worker.id)}`, {
      department_id: Number(department.value), zone_id: Number(zone.value),
    })
    opened.value = false
    emit('saved')
  } catch (err) { error.value = getErrorMessage(err) }
  finally { busy.value = false }
}
</script>

<template>
  <button v-if="!opened" class="btn btn-outline-primary btn-sm" @click="open">Edit allocation</button>
  <form v-else class="border rounded p-2" @submit.prevent="save">
    <label class="d-block">Department
      <select v-model="department" class="form-select form-select-sm" :disabled="busy">
        <option value="">Select department</option>
        <option v-for="d in departments" :key="d.id" :value="d.id">{{ d.name }}</option>
      </select>
    </label>
    <label class="d-block mt-2">Zone
      <select v-model="zone" class="form-select form-select-sm" :disabled="busy">
        <option value="">Select zone</option>
        <option v-for="z in zones" :key="z.id" :value="z.id">{{ z.name }}</option>
      </select>
    </label>
    <p class="small mt-2">Changing allocation returns unfinished tasks to their department queue.</p>
    <p v-if="error" role="alert" class="text-danger">{{ error }}</p>
    <button class="btn btn-primary btn-sm" :disabled="busy || !department || !zone">{{ busy ? 'Saving…' : 'Save allocation' }}</button>
    <button type="button" class="btn btn-link btn-sm" :disabled="busy" @click="opened = false">Cancel</button>
  </form>
</template>
