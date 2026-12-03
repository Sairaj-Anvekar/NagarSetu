<script setup>
import { nextTick, onBeforeUnmount, ref } from 'vue'

defineProps({ disabled: Boolean, hasPhoto: Boolean })
const emit = defineEmits(['photo', 'active'])
const video = ref(null)
const opened = ref(false)
const ready = ref(false)
const capturing = ref(false)
const error = ref('')
let stream = null
let generation = 0

function close() {
  generation += 1
  stream?.getTracks().forEach((track) => track.stop())
  stream = null
  if (video.value) video.value.srcObject = null
  opened.value = false
  ready.value = false
  capturing.value = false
  emit('active', false)
}

async function open() {
  if (opened.value) return
  error.value = ''
  if (!navigator.mediaDevices?.getUserMedia) {
    error.value = 'Camera access is unavailable. Open the HTTPS link in Chrome, or choose a photo below.'
    return
  }
  opened.value = true
  emit('active', true)
  const request = ++generation
  try {
    const incoming = await navigator.mediaDevices.getUserMedia({
      audio: false,
      video: { facingMode: { ideal: 'environment' } },
    })
    if (request !== generation) {
      incoming.getTracks().forEach((track) => track.stop())
      return
    }
    stream = incoming
    await nextTick()
    if (request !== generation) return
    video.value.srcObject = stream
    await video.value.play()
  } catch (err) {
    if (request !== generation) return
    close()
    if (err?.name === 'NotAllowedError' || err?.name === 'SecurityError') {
      error.value = 'Camera permission is blocked. Allow camera access in Chrome site settings and your phone settings, then try again. You can also choose a photo below.'
    } else if (err?.name === 'NotFoundError') {
      error.value = 'No camera was found. You can choose a photo below.'
    } else {
      error.value = 'Could not start the camera. Close other apps using it and try again, or choose a photo below.'
    }
  }
}

async function capture() {
  if (!ready.value || capturing.value || !video.value?.videoWidth) return
  capturing.value = true
  const request = generation
  try {
    const canvas = document.createElement('canvas')
    const scale = Math.min(1, 1600 / Math.max(video.value.videoWidth, video.value.videoHeight))
    canvas.width = Math.round(video.value.videoWidth * scale)
    canvas.height = Math.round(video.value.videoHeight * scale)
    const context = canvas.getContext('2d')
    if (!context) throw new Error('Canvas unavailable')
    context.drawImage(video.value, 0, 0, canvas.width, canvas.height)
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.9))
    if (request !== generation) return
    if (!blob) throw new Error('Empty photo')
    close()
    error.value = ''
    emit('photo', new File([blob], 'resolution.jpg', { type: 'image/jpeg' }))
  } catch {
    if (request !== generation) return
    capturing.value = false
    error.value = 'Could not capture this photo. Please try again or choose a photo below.'
  }
}

onBeforeUnmount(close)
</script>

<template>
  <div class="d-flex flex-column gap-2">
    <button v-if="!opened" type="button" class="btn btn-outline-primary w-100" :disabled="disabled" @click="open">
      {{ hasPhoto ? 'Retake photo' : 'Take photo' }}
    </button>
    <div v-else class="d-flex flex-column gap-2" aria-label="Camera">
      <p v-if="!ready" role="status" class="mb-0">Opening camera… Allow camera access if prompted.</p>
      <video ref="video" autoplay muted playsinline class="worker-camera-preview" aria-label="Live camera preview" @loadeddata="ready = true" />
      <button type="button" class="btn btn-primary" :disabled="!ready || capturing" @click="capture">
        {{ capturing ? 'Capturing…' : 'Capture photo' }}
      </button>
      <button type="button" class="btn btn-outline-secondary" @click="close">Cancel camera</button>
    </div>
    <p v-if="error" class="text-danger mb-0" role="alert">{{ error }}</p>
  </div>
</template>

<style scoped>
.worker-camera-preview {
  width: 100%;
  max-height: 360px;
  background: #111;
  border-radius: var(--ns-radius-control);
}
</style>
