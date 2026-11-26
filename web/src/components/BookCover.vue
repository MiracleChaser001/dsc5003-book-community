<template>
  <div class="cover-shell">
    <div
      v-show="!imageVisible"
      class="cover-placeholder"
      :style="palette"
      role="img"
      :aria-label="`${title || 'Book'} cover unavailable`"
    >
      <span class="initials">{{ initials }}</span>
      <span class="label">No cover</span>
    </div>

    <img
      v-if="showImage"
      class="cover-image"
      :class="{ 'is-ready': loaded }"
      :src="src"
      :alt="title || 'Book cover'"
      loading="lazy"
      decoding="async"
      @load="handleLoad"
      @error="handleError"
    >
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

/**
 * Cover image with a local fallback drawn from the title.
 *
 * Covers are hot-linked from an external service, so the image is treated as
 * optional decoration: the generated placeholder is always the base layer and
 * the image fades in on top of it once it has loaded. A failed request, an
 * offline browser, or an image that has not arrived within `wait` milliseconds
 * therefore never leaves an empty block in the grid.
 */
const props = defineProps({
  src: {
    type: String,
    default: ''
  },
  title: {
    type: String,
    default: ''
  },
  wait: {
    type: Number,
    default: 3000
  }
})

const failed = ref(false)
const loaded = ref(false)
const online = ref(typeof navigator === 'undefined' ? true : navigator.onLine !== false)

let timer = null

const showImage = computed(() => Boolean(props.src) && !failed.value && online.value)
const imageVisible = computed(() => showImage.value && loaded.value)

const palette = computed(() => {
  const text = props.title || 'Book'
  let hash = 0

  for (let index = 0; index < text.length; index += 1) {
    hash = (hash * 31 + text.charCodeAt(index)) % 360
  }

  return {
    background: `linear-gradient(150deg, hsl(${hash} 40% 93%), hsl(${(hash + 26) % 360} 36% 85%))`,
    color: `hsl(${hash} 32% 30%)`
  }
})

const STOP_WORDS = new Set(['the', 'a', 'an', 'of', 'and', 'to', 'in', 'on', 'for'])

const initials = computed(() => {
  const words = (props.title || '')
    .split(/\s+/)
    .map(word => Array.from(word).filter(char => /[\p{L}\p{N}]/u.test(char)).join(''))
    .filter(Boolean)

  if (!words.length) return 'BK'

  const meaningful = words.filter(word => !STOP_WORDS.has(word.toLowerCase()))
  const chosen = meaningful.length ? meaningful : words

  if (chosen.length === 1) return chosen[0].slice(0, 2).toUpperCase()

  return (Array.from(chosen[0])[0] + Array.from(chosen[1])[0]).toUpperCase()
})

function clearTimer() {
  if (timer !== null) {
    clearTimeout(timer)
    timer = null
  }
}

function startTimer() {
  clearTimer()
  if (!showImage.value) return

  timer = setTimeout(() => {
    if (!loaded.value) failed.value = true
  }, props.wait)
}

function handleLoad() {
  loaded.value = true
  clearTimer()
}

function handleError() {
  failed.value = true
  clearTimer()
}

function reset() {
  loaded.value = false
  failed.value = false
  startTimer()
}

function handleOffline() {
  online.value = false
  clearTimer()
}

function handleOnline() {
  online.value = true
  reset()
}

watch(() => props.src, reset)

onMounted(() => {
  startTimer()
  window.addEventListener('offline', handleOffline)
  window.addEventListener('online', handleOnline)
})

onBeforeUnmount(() => {
  clearTimer()
  window.removeEventListener('offline', handleOffline)
  window.removeEventListener('online', handleOnline)
})
</script>

<style scoped>
.cover-shell {
  /* Height comes from the caller; only the width is fixed here. */
  position: relative;
  width: 100%;
  overflow: hidden;
  border-radius: 4px;
  background: #f2f3f5;
}

.cover-image {
  position: absolute;
  inset: 0;
  display: block;
  width: 100%;
  height: 100%;
  object-fit: contain;
  opacity: 0;
  transition: opacity 0.2s ease;
}

.cover-image.is-ready {
  opacity: 1;
}

.cover-placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  width: 100%;
  height: 100%;
  user-select: none;
}

.initials {
  font-size: 30px;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.label {
  font-size: 11px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  opacity: 0.55;
}
</style>
