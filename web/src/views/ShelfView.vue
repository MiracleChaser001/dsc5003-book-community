
<template>
  <div class="shelf-page">
    <h1>My Shelf</h1>
    <p>Manage your personal book collection.</p>

    <el-tabs v-model="activeTab">
      <el-tab-pane label="Want to Read" name="want" />
      <el-tab-pane label="Reading" name="reading" />
      <el-tab-pane label="Finished" name="read" />
    </el-tabs>

    <el-alert
      v-if="errorMessage"
      :title="errorMessage"
      type="error"
      show-icon
      :closable="false"
      class="error-alert"
    >
      <router-link v-if="isUnauthorized" to="/login">
        Go to Login
      </router-link>
    </el-alert>

    <div v-loading="loading">
      <el-row :gutter="20">
        <el-col
          v-for="book in currentBooks"
          :key="book.book_id"
          :xs="24"
          :sm="12"
          :md="8"
          :lg="6"
        >
          <el-card class="book-card">
            <BookCover
              :src="book.cover_url"
              :title="book.title"
              class="book-cover"
            />

            <h3>
              <router-link :to="`/books/${book.book_id}`">
                {{ book.title }}
              </router-link>
            </h3>

            <p>Publisher: {{ book.publisher_name || 'Unknown' }}</p>
            <p>Year: {{ book.publish_year || 'Unknown' }}</p>
            <p>
              Rating:
              {{ book.avg_rating != null
                ? Number(book.avg_rating).toFixed(2)
                : 'Not rated' }}
            </p>

            <el-select
              :model-value="book.status"
              placeholder="Change status"
              class="status-select"
              @change="changeStatus(book, $event)"
            >
              <el-option label="Want to Read" value="want" />
              <el-option label="Reading" value="reading" />
              <el-option label="Finished" value="read" />
            </el-select>

            <el-button
              type="danger"
              plain
              class="remove-button"
              :loading="removingId === book.book_id"
              @click="removeBook(book.book_id)"
            >
              Remove
            </el-button>
          </el-card>
        </el-col>
      </el-row>

      <el-empty
        v-if="!loading && currentBooks.length === 0"
        description="No books in this category yet."
      />
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import axios from 'axios'
import { ElMessage } from 'element-plus'
import BookCover from '../components/BookCover.vue'

const api = axios.create({
  baseURL: '/api',
  withCredentials: true
})

const activeTab = ref('want')
const shelfBooks = ref([])
const loading = ref(false)
const removingId = ref(null)
const errorMessage = ref('')
const isUnauthorized = ref(false)

const currentBooks = computed(() => {
  return shelfBooks.value.filter(
    book => book.status === activeTab.value
  )
})

function getErrorMessage(error) {
  const data = error.response?.data

  return (
    data?.message ||
    data?.error?.message ||
    (typeof data?.error === 'string' ? data.error : null) ||
    'Something went wrong. Please try again.'
  )
}

// Load books from the logged-in user's shelf
async function loadShelf() {
  loading.value = true
  errorMessage.value = ''
  isUnauthorized.value = false

  try {
    const response = await api.get('/me/shelf', {
      params: {
        status: activeTab.value,
        page: 1,
        page_size: 100
      }
    })

    shelfBooks.value = (response.data.items || []).map(item => ({
      ...item.book,
      status: item.status,
      updated_at: item.updated_at
    }))
  } catch (error) {
    errorMessage.value = getErrorMessage(error)
    isUnauthorized.value = error.response?.status === 401
    shelfBooks.value = []
  } finally {
    loading.value = false
  }
}

// Update reading status in the database
async function changeStatus(book, newStatus) {
  if (!newStatus || newStatus === book.status) return

  try {
    await api.put(
      `/books/${book.book_id}/reading-status`,
      { status: newStatus }
    )

    book.status = newStatus
    ElMessage.success('Reading status updated successfully!')
  } catch (error) {
    ElMessage.error(getErrorMessage(error))
    await loadShelf()
  }
}

// Remove a book from the database shelf
async function removeBook(bookId) {
  removingId.value = bookId

  try {
    await api.delete(`/books/${bookId}/reading-status`)

    shelfBooks.value = shelfBooks.value.filter(
      book => book.book_id !== bookId
    )

    ElMessage.success('Book removed from your shelf.')
  } catch (error) {
    ElMessage.error(getErrorMessage(error))
  } finally {
    removingId.value = null
  }
}

// Reload when switching categories
watch(activeTab, () => {
  loadShelf()
})

onMounted(() => {
  loadShelf()
})
</script>

<style scoped>
.shelf-page {
  padding: 40px;
}

.book-card {
  margin-bottom: 20px;
  min-height: 280px;
}

.book-card h3 {
  color: #303133;
}

.book-card h3 a {
  color: inherit;
  text-decoration: none;
}

.book-card h3 a:hover {
  color: #409eff;
}

.book-card p {
  color: #606266;
}

.book-cover {
  display: block;
  width: 100%;
  height: 180px;
  object-fit: contain;
  margin-bottom: 12px;
}

.status-select {
  width: 100%;
  margin-top: 10px;
}

.remove-button {
  width: 100%;
  margin-top: 12px;
  margin-left: 0;
}

.error-alert {
  margin-bottom: 20px;
}
</style>

