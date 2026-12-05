<script setup>
import { RouterLink, useRouter } from 'vue-router'

defineOptions({ inheritAttrs: false })
const props = defineProps({ to: { type: String, default: '/worker' } })
const router = useRouter()

function returnToList(event, navigate) {
  // Keep normal browser behaviour for new tabs and modified clicks.
  if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey ||
      event.shiftKey || event.altKey || event.currentTarget?.target === '_blank') return
  const destination = router.resolve(props.to).fullPath
  if (router.options.history.state.back === destination) {
    event.preventDefault()
    router.back()
  } else {
    // A directly opened task has no parent entry to return to.
    navigate(event)
  }
}
</script>

<template>
  <RouterLink v-slot="{ href, navigate }" :to="to" replace custom>
    <a v-bind="$attrs" :href="href" @click="returnToList($event, navigate)"><slot /></a>
  </RouterLink>
</template>
