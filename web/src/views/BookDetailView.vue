
<template>
  <div class="book-detail-page">
    <el-button @click="$router.back()">Back</el-button>

    <div v-if="loading" class="loading-area">
      <el-skeleton :rows="6" animated />
    </div>

    <el-alert
      v-else-if="error"
      :title="error"
      type="error"
      show-icon
      :closable="false"
    />

    <template v-else-if="book">
      <div class="book-info">
        <h1>{{ book.title }}</h1>

        <div class="book-layout">
          <div class="cover-area">
            <BookCover
              :src="book.cover_url"
              :title="book.title"
              class="book-cover"
            />
          </div>

          <el-card class="detail-card">
            <p>
              <strong>Author:</strong>
              {{ book.authors?.map(author => author.name).join(', ') || 'Unknown' }}
            </p>

            <p>
              <strong>Publisher:</strong>
              {{ book.publisher_name || 'Unknown' }}
            </p>

            <p>
              <strong>Publish Year:</strong>
              {{ book.publish_year || 'Unknown' }}
            </p>

            <p>
              <strong>ISBN:</strong>
              {{ book.isbn || 'Unknown' }}
            </p>

            <p>
              <strong>Rating:</strong>
              <el-rate :model-value="book.avg_rating" disabled allow-half />
              <span class="rating-text">
                {{ Number(book.avg_rating || 0).toFixed(2) }}
                ({{ book.review_count }} reviews)
              </span>
            </p>

            <div v-if="book.tags?.length" class="tag-area">
              <strong>Tags:</strong>
              <el-tag
                v-for="tag in book.tags"
                :key="tag.tag_id"
                class="book-tag"
              >
                {{ tag.name }}
              </el-tag>
            </div>

            <el-divider />

            <div class="shelf-section">
              <h3>My Reading Shelf</h3>

              <div v-if="sessionLoading || shelfLoading">
                <el-skeleton :rows="1" animated />
              </div>

              <template v-else-if="authenticated">
                <p>
                  <strong>Reading Status:</strong>
                </p>

                <div class="shelf-controls">
                  <el-select
                    v-model="selectedStatus"
                    placeholder="Choose reading status"
                    style="width: 210px"
                  >
                    <el-option label="Want to Read" value="want" />
                    <el-option label="Reading" value="reading" />
                    <el-option label="Read" value="read" />
                  </el-select>

                  <el-button
                    type="primary"
                    :loading="shelfSaving"
                    :disabled="!selectedStatus"
                    @click="saveShelfStatus"
                  >
                    Save to Shelf
                  </el-button>
                </div>

                <p v-if="readingStatus" class="current-status">
                  Current status:
                  <strong>{{ statusLabel(readingStatus) }}</strong>
                </p>

                <el-button
                  v-if="readingStatus"
                  type="danger"
                  plain
                  :loading="shelfSaving"
                  @click="removeFromShelf"
                >
                  Remove from Shelf
                </el-button>
              </template>

              <el-alert
                v-else
                title="Please log in to add books to your shelf."
                type="info"
                show-icon
                :closable="false"
              >
                <template #default>
                  <router-link to="/login">Go to Login</router-link>
                </template>
              </el-alert>

              <el-alert
                v-if="shelfError"
                :title="shelfError"
                type="error"
                show-icon
                :closable="false"
                class="shelf-message"
              />

              <el-alert
                v-if="shelfSuccess"
                :title="shelfSuccess"
                type="success"
                show-icon
                :closable="false"
                class="shelf-message"
              />
            </div>
          </el-card>
        </div>
      </div>

      <div class="reviews-section">
        <el-divider />

        <h2>Reviews ({{ reviewsTotal }})</h2>

        <div v-if="reviewsLoading" class="loading-area">
          <el-skeleton :rows="3" animated />
        </div>

        <template v-else>
          <div v-if="reviews.length">
            <el-card
              v-for="review in reviews"
              :key="review.review_id"
              class="review-card"
            >
              <div class="review-header">
                <strong>{{ review.username }}</strong>

                <div class="review-actions">
                  <el-rate
                    v-if="editingId !== review.review_id"
                    :model-value="review.rating"
                    disabled
                  />

                  <template v-if="isOwner(review) && editingId !== review.review_id">
                    <el-button link type="primary" @click="startEdit(review)">
                      Edit
                    </el-button>
                    <el-button
                      link
                      type="danger"
                      :loading="deletingId === review.review_id"
                      @click="removeReview(review)"
                    >
                      Delete
                    </el-button>
                  </template>
                </div>
              </div>

              <template v-if="editingId === review.review_id">
                <div class="edit-box">
                  <el-rate v-model="editRating" />

                  <el-input
                    v-model="editContent"
                    type="textarea"
                    :rows="4"
                    maxlength="10000"
                    show-word-limit
                    placeholder="Share your thoughts about this book..."
                  />

                  <div class="edit-actions">
                    <el-button
                      type="primary"
                      :loading="savingId === review.review_id"
                      :disabled="editRating === 0"
                      @click="saveEdit(review)"
                    >
                      Save
                    </el-button>
                    <el-button @click="cancelEdit">Cancel</el-button>
                  </div>
                </div>
              </template>

              <template v-else>
                <p v-if="review.content">{{ review.content }}</p>
                <p v-else class="empty-content">No written comment.</p>

                <small>
                  {{ formatDate(review.created_at) }}
                  <span v-if="review.updated_at !== review.created_at">
                    · edited {{ formatDate(review.updated_at) }}
                  </span>
                </small>
              </template>
            </el-card>
          </div>

          <el-empty v-else description="No reviews yet." />
        </template>

        <el-divider />

        <div v-if="sessionLoading">
          <el-skeleton :rows="2" animated />
        </div>

        <template v-else-if="authenticated">
          <ReviewForm
            ref="reviewFormRef"
            :loading="submitting"
            @submit="addReview"
          />
        </template>

        <el-alert
          v-else
          title="Please log in to write a review."
          type="info"
          show-icon
          :closable="false"
        >
          <template #default>
            <router-link to="/login">Go to Login</router-link>
          </template>
        </el-alert>

        <el-alert
          v-if="submitError"
          :title="submitError"
          type="error"
          show-icon
          :closable="false"
          class="submit-message"
        />

        <el-alert
          v-if="submitSuccess"
          title="Your review has been submitted successfully."
          type="success"
          show-icon
          :closable="false"
          class="submit-message"
        />
      </div>
    </template>

    <el-empty v-else description="Book not found." />
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import axios from 'axios'
import { ElMessage, ElMessageBox } from 'element-plus'
import BookCover from '../components/BookCover.vue'
import ReviewForm from './ReviewForm.vue'

const route = useRoute()

const book = ref(null)
const reviews = ref([])
const reviewsTotal = ref(0)

const loading = ref(true)
const reviewsLoading = ref(false)
const sessionLoading = ref(true)
const authenticated = ref(false)
const currentUserId = ref(null)

const editingId = ref(null)
const editRating = ref(0)
const editContent = ref('')
const savingId = ref(null)
const deletingId = ref(null)

const submitting = ref(false)
const error = ref('')
const submitError = ref('')
const submitSuccess = ref(false)

const reviewFormRef = ref(null)

const readingStatus = ref(null)
const selectedStatus = ref('')
const shelfLoading = ref(false)
const shelfSaving = ref(false)
const shelfError = ref('')
const shelfSuccess = ref('')

const api = axios.create({
  baseURL: '/api',
  withCredentials: true
})

async function loadBook() {
  loading.value = true
  error.value = ''
  book.value = null

  try {
    const response = await api.get(`/books/${route.params.id}`)
    book.value = response.data
  } catch (err) {
    error.value =
      err.response?.data?.message ||
      err.response?.data?.error?.message ||
      'Unable to load book information.'
  } finally {
    loading.value = false
  }
}

async function loadReviews() {
  reviewsLoading.value = true

  try {
    const response = await api.get(
      `/books/${route.params.id}/reviews`,
      { params: { page: 1, page_size: 20 } }
    )

    reviews.value = response.data.items || []
    reviewsTotal.value = response.data.total || 0
  } catch (err) {
    console.error('Failed to load reviews:', err)
  } finally {
    reviewsLoading.value = false
  }
}

async function checkSession() {
  sessionLoading.value = true

  try {
    const response = await api.get('/auth/session')
    authenticated.value = response.data.authenticated
    currentUserId.value = response.data.user_id ?? null

    if (authenticated.value) {
      await loadReadingStatus()
    }
  } catch (err) {
    authenticated.value = false
    currentUserId.value = null
  } finally {
    sessionLoading.value = false
  }
}

async function loadReadingStatus() {
  if (!authenticated.value) return

  shelfLoading.value = true
  shelfError.value = ''

  try {
    const response = await api.get(
      `/books/${route.params.id}/reading-status`
    )

    readingStatus.value = response.data.status || null
    selectedStatus.value = readingStatus.value || ''
  } catch (err) {
    shelfError.value =
      err.response?.data?.message ||
      'Unable to load reading status.'
  } finally {
    shelfLoading.value = false
  }
}

function statusLabel(status) {
  const labels = {
    want: 'Want to Read',
    reading: 'Reading',
    read: 'Read'
  }

  return labels[status] || status
}

async function saveShelfStatus() {
  if (!authenticated.value || !selectedStatus.value || shelfSaving.value) {
    return
  }

  shelfSaving.value = true
  shelfError.value = ''
  shelfSuccess.value = ''

  try {
    const response = await api.put(
      `/books/${route.params.id}/reading-status`,
      { status: selectedStatus.value }
    )

    readingStatus.value = response.data.status || selectedStatus.value
    selectedStatus.value = readingStatus.value
    shelfSuccess.value = 'Book successfully saved to your shelf.'
  } catch (err) {
    if (err.response?.status === 401) {
      authenticated.value = false
      shelfError.value = 'Your session has expired. Please log in again.'
    } else {
      shelfError.value =
        err.response?.data?.message ||
        err.response?.data?.error?.message ||
        'Failed to save reading status.'
    }
  } finally {
    shelfSaving.value = false
  }
}

async function removeFromShelf() {
  if (!authenticated.value || shelfSaving.value) return

  shelfSaving.value = true
  shelfError.value = ''
  shelfSuccess.value = ''

  try {
    await api.delete(
      `/books/${route.params.id}/reading-status`
    )

    readingStatus.value = null
    selectedStatus.value = ''
    shelfSuccess.value = 'Book removed from your shelf.'
  } catch (err) {
    if (err.response?.status === 401) {
      authenticated.value = false
      shelfError.value = 'Your session has expired. Please log in again.'
    } else {
      shelfError.value =
        err.response?.data?.message ||
        err.response?.data?.error?.message ||
        'Failed to remove book from shelf.'
    }
  } finally {
    shelfSaving.value = false
  }
}

async function addReview(review) {
  if (!authenticated.value || submitting.value) return

  submitting.value = true
  submitError.value = ''
  submitSuccess.value = false

  try {
    const response = await api.post(
      `/books/${route.params.id}/reviews`,
      {
        rating: review.rating,
        content: review.content
      }
    )

    const savedReview = response.data.review

    const existingIndex = reviews.value.findIndex(
      item => item.review_id === savedReview.review_id
    )

    if (existingIndex >= 0) {
      reviews.value.splice(existingIndex, 1)
    } else {
      reviewsTotal.value += 1
    }

    reviews.value.unshift(savedReview)

    if (response.data.book_rating && book.value) {
      book.value.avg_rating = response.data.book_rating.avg_rating
      book.value.review_count = response.data.book_rating.review_count
    }

    reviewFormRef.value?.reset()
    submitSuccess.value = true
  } catch (err) {
    if (err.response?.status === 401) {
      authenticated.value = false
      submitError.value = 'Your session has expired. Please log in again.'
    } else {
      submitError.value =
        err.response?.data?.message ||
        err.response?.data?.error?.message ||
        'Failed to submit review. Please try again.'
    }
  } finally {
    submitting.value = false
  }
}

function isOwner(review) {
  return currentUserId.value !== null && review.user_id === currentUserId.value
}

function startEdit(review) {
  editingId.value = review.review_id
  editRating.value = review.rating
  editContent.value = review.content || ''
  submitError.value = ''
}

function cancelEdit() {
  editingId.value = null
  editRating.value = 0
  editContent.value = ''
}

function applyBookRating(bookRating) {
  if (!bookRating || !book.value) return

  book.value.avg_rating = bookRating.avg_rating
  book.value.review_count = bookRating.review_count
}

function errorMessage(error) {
  if (error.response?.status === 401) {
    authenticated.value = false
    return 'Your session has expired. Please log in again.'
  }
  if (error.response?.status === 403) {
    return 'You can only change your own review.'
  }
  if (error.response?.status === 404) {
    return 'This review no longer exists.'
  }

  return (
    error.response?.data?.message ||
    error.response?.data?.error?.message ||
    'The request could not be completed. Please try again.'
  )
}

async function saveEdit(review) {
  if (savingId.value !== null || editRating.value === 0) return

  savingId.value = review.review_id
  submitError.value = ''

  try {
    const response = await api.put(`/reviews/${review.review_id}`, {
      rating: editRating.value,
      content: editContent.value.trim() || null
    })

    const index = reviews.value.findIndex(
      item => item.review_id === review.review_id
    )

    if (index >= 0) {
      reviews.value.splice(index, 1, response.data.review)
    }

    applyBookRating(response.data.book_rating)
    cancelEdit()
    ElMessage.success('Review updated.')
  } catch (error) {
    submitError.value = errorMessage(error)

    if (error.response?.status === 404) {
      reviews.value = reviews.value.filter(
        item => item.review_id !== review.review_id
      )
      reviewsTotal.value = Math.max(0, reviewsTotal.value - 1)
      cancelEdit()
    }
  } finally {
    savingId.value = null
  }
}

async function removeReview(review) {
  if (deletingId.value !== null) return

  try {
    await ElMessageBox.confirm(
      'Delete your review of this book? The book rating is recalculated afterwards.',
      'Delete review',
      {
        type: 'warning',
        confirmButtonText: 'Delete',
        cancelButtonText: 'Cancel'
      }
    )
  } catch (cancelled) {
    return
  }

  deletingId.value = review.review_id
  submitError.value = ''

  try {
    const response = await api.delete(`/reviews/${review.review_id}`)

    reviews.value = reviews.value.filter(
      item => item.review_id !== review.review_id
    )
    reviewsTotal.value = Math.max(0, reviewsTotal.value - 1)
    applyBookRating(response.data.book_rating)
    cancelEdit()
    ElMessage.success('Review deleted.')
  } catch (error) {
    submitError.value = errorMessage(error)

    if (error.response?.status === 404) {
      reviews.value = reviews.value.filter(
        item => item.review_id !== review.review_id
      )
      reviewsTotal.value = Math.max(0, reviewsTotal.value - 1)
      cancelEdit()
    }
  } finally {
    deletingId.value = null
  }
}

function formatDate(value) {
  if (!value) return ''

  const date = new Date(value)

  if (Number.isNaN(date.getTime())) return ''

  return date.toLocaleString()
}

watch(
  () => route.params.id,
  async () => {
    submitError.value = ''
    submitSuccess.value = false
    shelfError.value = ''
    shelfSuccess.value = ''
    cancelEdit()

    await loadBook()

    if (book.value) {
      await loadReviews()

      if (authenticated.value) {
        await loadReadingStatus()
      }
    } else {
      reviews.value = []
      reviewsTotal.value = 0
    }
  },
  { immediate: true }
)

checkSession()
</script>

<style scoped>
.book-detail-page {
  padding: 40px;
  max-width: 1100px;
  margin: 0 auto;
}

.book-info {
  margin-top: 30px;
}

.book-info h1 {
  margin-bottom: 25px;
}

.book-layout {
  display: flex;
  gap: 30px;
  align-items: flex-start;
}

.cover-area {
  width: 200px;
  flex-shrink: 0;
}

.book-cover {
  width: 200px;
  height: 280px;
}

.detail-card {
  flex: 1;
  max-width: 700px;
}

.detail-card p {
  font-size: 16px;
  color: #606266;
  margin: 15px 0;
}

.rating-text {
  margin-left: 10px;
  font-size: 14px;
}

.tag-area {
  margin-top: 20px;
}

.book-tag {
  margin: 5px;
}

.shelf-section {
  margin-top: 20px;
}

.shelf-section h3 {
  margin-bottom: 18px;
}

.shelf-controls {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  align-items: center;
}

.current-status {
  margin-top: 15px;
}

.shelf-message {
  margin-top: 12px;
}

.reviews-section {
  margin-top: 35px;
}

.review-card {
  max-width: 800px;
  margin: 15px 0;
}

.review-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 15px;
}

.review-actions {
  display: flex;
  align-items: center;
  gap: 6px;
}

.edit-box {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 10px;
}

.edit-actions {
  display: flex;
  gap: 10px;
}

.review-card p {
  line-height: 1.6;
  white-space: pre-wrap;
}

.empty-content {
  color: #909399;
}

.review-card small {
  color: #909399;
}

.loading-area {
  margin: 25px 0;
}

.submit-message {
  margin-top: 15px;
  max-width: 800px;
}

@media (max-width: 650px) {
  .book-detail-page {
    padding: 20px;
  }

  .book-layout {
    flex-direction: column;
  }
}
</style>

