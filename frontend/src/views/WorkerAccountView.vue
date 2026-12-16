<script setup>
import { computed, onMounted, ref } from 'vue'
import http from '../api/http'
import { getErrorMessage } from '../utils/apiError'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { getLoginRoute } from '../utils/loginRoute'
import { labelOf } from '../utils/labelOf'
import WorkerHeader from '../components/worker/WorkerHeader.vue'
import AccountProfileCard from '../components/worker/AccountProfileCard.vue'
import AccountInfoRows from '../components/worker/AccountInfoRows.vue'
import InstallCard from '../components/worker/InstallCard.vue'

const router = useRouter()
const auth = useAuthStore()
const photo = ref(null)
const busy = ref(false)
const message = ref('')
const photoPath = '/workers/me/photo'

async function syncPhoto(file) {
  busy.value = true
  message.value = ''
  try {
    if (file) {
      const body = new FormData()
      body.append('photo', file)
      const { data } = await http.post(photoPath, body)
      photo.value = data.photo
      message.value = 'Photo updated'
    } else {
      const { data } = await http.get(photoPath)
      photo.value = data.photo
    }
  } catch (err) {
    message.value = file ? getErrorMessage(err) : 'Could not load profile photo.'
  } finally {
    busy.value = false
  }
}

function selectPhoto(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (file) syncPhoto(file)
}

onMounted(() => syncPhoto())

const workerName = computed(() => {
  const name = auth.user?.name
  return typeof name === 'string' && name.trim() ? name.trim() : 'Worker'
})

const department = computed(() => labelOf(auth.user?.department))
const zone = computed(() => labelOf(auth.user?.zone))
const phone = computed(() => auth.user?.phone || '')

function handleLogout() {
  const role = auth.role
  const currentPath = router.currentRoute.value?.path
  auth.logout()
  router.replace(getLoginRoute({ role, currentPath }))
}
</script>

<template>
  <div class="worker-account-page">
    <WorkerHeader variant="title" title="Account" />

    <main class="worker-account-page__content">
      <div class="worker-account-page__profile-wrap">
        <AccountProfileCard :name="workerName" :photo="photo">
          <label class="photo-picker">
            {{ photo ? 'Change photo' : 'Add photo' }}
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              :disabled="busy"
              @change="selectPhoto"
            />
          </label>
          <small v-if="message || busy" role="status">{{ busy ? 'Please wait…' : message }}</small>
        </AccountProfileCard>
      </div>

      <AccountInfoRows
        :department="department"
        :zone="zone"
        :phone="phone"
      />

      <InstallCard />

      <button
        type="button"
        class="btn btn-outline-secondary worker-account-logout-btn w-100"
        @click="handleLogout"
      >
        Log out
      </button>

      <p class="worker-account-footer-note mb-0">
        An internet connection is required to use NagarSetu.
      </p>
    </main>
  </div>
</template>

<style scoped>
.photo-picker {
  position: relative;
  display: flex;
  align-items: center;
  min-height: 44px;
  width: fit-content;
  color: #096679;
  font-size: 14px;
  font-weight: 600;
}
.photo-picker:focus-within { outline: 2px solid #096679; }
.photo-picker input {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  opacity: 0;
  cursor: pointer;
}

.worker-account-page {
  min-height: 100%;
  background-color: var(--ns-worker-page-bg, #f3f6fa);
  box-sizing: border-box;
}

.worker-account-page__content {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 12px 16px 0;
}

.worker-account-page__profile-wrap {
  margin-top: 0;
  position: relative;
  z-index: 2;
}

.worker-account-logout-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 44px;
  background-color: #ffffff;
  border: 1.5px solid #fca5a5;
  color: #b91c1c;
  font-family: var(--ns-font-display);
  font-size: 15px;
  font-weight: 700;
  border-radius: 14px;
  cursor: pointer;
  transition:
    background-color var(--ns-duration-fast, 140ms) ease,
    border-color var(--ns-duration-fast, 140ms) ease,
    color var(--ns-duration-fast, 140ms) ease;
}

.worker-account-logout-btn:hover {
  background-color: #fef2f2;
  border-color: #f87171;
  color: #991b1b;
}

.worker-account-logout-btn:focus-visible {
  outline: 2px solid var(--ns-span, #14a89a);
  outline-offset: 2px;
}

.worker-account-footer-note {
  font-family: var(--ns-font-body);
  font-size: 12px;
  line-height: 1.4;
  color: #5f6f7e;
  text-align: center;
  padding: 8px 16px 0;
}
</style>
