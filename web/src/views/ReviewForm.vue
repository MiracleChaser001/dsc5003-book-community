
<template>
  <div class="review-form">
    <h2>Write a Review</h2>

    <el-form label-position="top">
      <el-form-item label="Your Rating">
        <el-rate v-model="rating" />
      </el-form-item>

      <el-form-item label="Your Review">
        <el-input
          v-model="content"
          type="textarea"
          :rows="5"
          placeholder="Share your thoughts about this book..."
          maxlength="2000"
          show-word-limit
        />
      </el-form-item>

      <el-button
        type="primary"
        :disabled="rating === 0 || !content.trim() || loading"
        :loading="loading"
        @click="submitReview"
      >
        Submit Review
      </el-button>
    </el-form>
  </div>
</template>

<script setup>
import { ref } from 'vue'

defineProps({
  loading: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['submit'])

const rating = ref(0)
const content = ref('')

function submitReview() {
  if (rating.value === 0 || !content.value.trim()) {
    return
  }

  emit('submit', {
    rating: rating.value,
    content: content.value.trim()
  })
}

function reset() {
  rating.value = 0
  content.value = ''
}

defineExpose({ reset })
</script>

<style scoped>
.review-form {
  max-width: 600px;
  padding: 24px;
}

.review-form h2 {
  margin-bottom: 20px;
}
</style>
