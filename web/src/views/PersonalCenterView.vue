
<template>
  <div class="personal-page">
    <div class="page-header">
      <div>
        <h1>Personal Center</h1>
        <p>Manage your profile, reading activity and reviews.</p>
      </div>
      <el-button type="danger" plain @click="handleLogout" :loading="logoutLoading">
        Log Out
      </el-button>
    </div>

    <el-skeleton v-if="loading" :rows="6" animated />

    <template v-else-if="user">
      <!-- User Profile -->
      <el-card class="profile-card">
        <div class="profile-header">
          <el-avatar :size="76" class="user-avatar">
            {{ user.username?.charAt(0)?.toUpperCase() || 'U' }}
          </el-avatar>

          <div>
            <h2>{{ user.username }}</h2>
            <p>{{ user.email }}</p>
            <el-tag type="success">Logged In</el-tag>
          </div>
        </div>

        <el-divider />

        <div class="profile-details">
          <p><strong>Username:</strong> {{ user.username }}</p>
          <p><strong>Email:</strong> {{ user.email }}</p>
          <p><strong>Member Since:</strong> {{ formatDate(user.created_at) }}</p>
        </div>
      </el-card>

      <!-- Reading Statistics -->
      <el-card class="section-card">
        <h2>Reading Statistics</h2>

        <el-row :gutter="20">
          <el-col :xs="24" :sm="8">
            <div class="stat-item">
              <h3>{{ statistics.want }}</h3>
              <p>Want to Read</p>
            </div>
          </el-col>

          <el-col :xs="24" :sm="8">
            <div class="stat-item">
              <h3>{{ statistics.reading }}</h3>
              <p>Currently Reading</p>
            </div>
          </el-col>

          <el-col :xs="24" :sm="8">
            <div class="stat-item">
              <h3>{{ statistics.read }}</h3>
              <p>Finished Reading</p>
            </div>
          </el-col>
        </el-row>
      </el-card>

      <!-- Recent Books -->
      <el-card class="section-card">
        <div class="section-header">
          <h2>My Recent Books</h2>
          <el-button link type="primary" @click="router.push('/shelf')">
            View My Shelf
          </el-button>
        </div>

        <div v-if="recentBooks.length">
          <div
            v-for="item in recentBooks"
            :key="item.book.book_id"
            class="recent-book"
          >
            <div class="book-info">
              <strong>{{ item.book.title }}</strong>
              <p>{{ item.book.publisher_name || 'Unknown Publisher' }}</p>
            </div>

            <el-tag :type="statusType(item.status)">
              {{ statusLabel(item.status) }}
            </el-tag>

            <el-button
              link
              type="primary"
              @click="router.push(`/books/${item.book.book_id}`)"
            >
              Details
            </el-button>
          </div>
        </div>

        <el-empty v-else description="You have not added any books to your shelf yet." />
      </el-card>

      <!-- My Reviews -->
      <el-card class="section-card">
        <div class="section-header">
          <h2>My Reviews</h2>
          <span class="review-count">{{ reviewTotal }} reviews</span>
        </div>

        <div v-if="myReviews.length">
          <div
            v-for="review in myReviews"
            :key="review.review_id"
            class="my-review"
          >
            <div class="review-heading">
              <strong>{{ review.book?.title || 'Unknown Book' }}</strong>

              <div class="review-actions">
                <el-button
                  link
                  type="primary"
                  @click="router.push(`/books/${review.book_id}`)"
                >
                  View Book
                </el-button>

                <el-button
                  link
                  type="danger"
                  :loading="deletingId === review.review_id"
                  @click="deleteReview(review)"
                >
                  Delete
                </el-button>
              </div>
            </div>

            <el-rate :model-value="review.rating" disabled />

            <p class="review-content">{{ review.content }}</p>
            <span class="review-date">
              Updated: {{ formatDate(review.updated_at) }}
            </span>
          </div>
        </div>

        <el-empty v-else description="You have not written any reviews yet." />
      </el-card>
    </template>

    <el-empty
      v-else
      description="Please log in to view your personal center."
    >
      <el-button type="primary" @click="router.push('/login')">
        Go to Login
      </el-button>
    </el-empty>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import axios from 'axios'
import { ElMessage, ElMessageBox } from 'element-plus'

const router = useRouter()

const api = axios.create({
  baseURL: '/api',
  withCredentials: true
})

const loading = ref(true)
const logoutLoading = ref(false)

const user = ref(null)

const statistics = ref({
  want: 0,
  reading: 0,
  read: 0
})

const recentBooks = ref([])
const myReviews = ref([])
const reviewTotal = ref(0)
const deletingId = ref(null)

function formatDate(value) {
  if (!value) return 'N/A'

  const date = new Date(value)

  if (Number.isNaN(date.getTime())) return 'N/A'

  return date.toLocaleDateString()
}

function statusLabel(status) {
  const labels = {
    want: 'Want to Read',
    reading: 'Reading',
    read: 'Finished'
  }

  return labels[status] || status
}

function statusType(status) {
  const types = {
    want: 'info',
    reading: 'warning',
    read: 'success'
  }

  return types[status] || 'info'
}

async function loadPersonalCenter() {
  loading.value = true

  try {
    // Get current user's profile
    const profileResponse = await api.get('/me')
    user.value = profileResponse.data

    // Load shelf statistics, recent books and reviews
    const results = await Promise.allSettled([
      api.get('/me/shelf', {
        params: { status: 'want', page: 1, page_size: 1 }
      }),
      api.get('/me/shelf', {
        params: { status: 'reading', page: 1, page_size: 1 }
      }),
      api.get('/me/shelf', {
        params: { status: 'read', page: 1, page_size: 1 }
      }),
      api.get('/me/shelf', {
        params: { page: 1, page_size: 5 }
      }),
      api.get('/me/reviews', {
        params: { page: 1, page_size: 10 }
      })
    ])

    // Reading statistics
    if (results[0].status === 'fulfilled') {
      statistics.value.want = results[0].value.data.total
    }

    if (results[1].status === 'fulfilled') {
      statistics.value.reading = results[1].value.data.total
    }

    if (results[2].status === 'fulfilled') {
      statistics.value.read = results[2].value.data.total
    }

    // Recent books
    if (results[3].status === 'fulfilled') {
      recentBooks.value = results[3].value.data.items || []
    }

    // Reviews written by current user
    if (results[4].status === 'fulfilled') {
      myReviews.value = results[4].value.data.items || []
      reviewTotal.value = results[4].value.data.total || 0
    }

    if (results.some(result => result.status === 'rejected')) {
      ElMessage.warning('Some personal center information could not be loaded.')
    }
  } catch (error) {
    if (error.response?.status === 401) {
      user.value = null
      ElMessage.warning('Please log in first.')
      router.push('/login')
    } else {
      ElMessage.error('Failed to load personal information.')
      console.error(error)
    }
  } finally {
    loading.value = false
  }
}

async function deleteReview(review) {
  if (deletingId.value !== null) return

  try {
    await ElMessageBox.confirm(
      `Delete your review of "${review.book?.title || 'this book'}"? The book rating is recalculated afterwards.`,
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

  try {
    await api.delete(`/reviews/${review.review_id}`)

    myReviews.value = myReviews.value.filter(
      item => item.review_id !== review.review_id
    )
    reviewTotal.value = Math.max(0, reviewTotal.value - 1)
    ElMessage.success('Review deleted.')
  } catch (error) {
    if (error.response?.status === 401) {
      ElMessage.error('Your session has expired. Please log in again.')
      router.push('/login')
    } else if (error.response?.status === 404) {
      myReviews.value = myReviews.value.filter(
        item => item.review_id !== review.review_id
      )
      reviewTotal.value = Math.max(0, reviewTotal.value - 1)
      ElMessage.warning('This review no longer exists.')
    } else {
      ElMessage.error('Failed to delete the review. Please try again.')
    }
  } finally {
    deletingId.value = null
  }
}

async function handleLogout() {
  logoutLoading.value = true

  try {
    await api.post('/auth/logout')
    ElMessage.success('Logged out successfully.')
    router.push('/login')
  } catch (error) {
    ElMessage.error('Logout failed. Please try again.')
    console.error(error)
  } finally {
    logoutLoading.value = false
  }
}

onMounted(() => {
  loadPersonalCenter()
})
</script>

<style scoped>
.personal-page {
  max-width: 1100px;
  margin: 0 auto;
  padding: 35px 25px;
}

.page-header,
.section-header,
.profile-header,
.recent-book,
.review-heading {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 15px;
}

.page-header {
  margin-bottom: 25px;
}

.page-header h1 {
  margin-bottom: 8px;
}

.page-header p,
.profile-header p,
.recent-book p {
  color: #909399;
}

.profile-card,
.section-card {
  margin-bottom: 22px;
  border-radius: 10px;
}

.profile-header {
  justify-content: flex-start;
}

.profile-header h2 {
  margin-bottom: 8px;
}

.user-avatar {
  background: #409eff;
  font-size: 28px;
}

.profile-details p {
  margin: 12px 0;
  color: #606266;
}

.stat-item {
  text-align: center;
  padding: 20px 0;
}

.stat-item h3 {
  font-size: 32px;
  color: #409eff;
  margin-bottom: 8px;
}

.stat-item p {
  color: #606266;
}

.recent-book {
  padding: 16px 0;
  border-bottom: 1px solid #ebeef5;
}

.book-info {
  flex: 1;
}

.recent-book p {
  margin-top: 6px;
  font-size: 13px;
}

.my-review {
  padding: 18px 0;
  border-bottom: 1px solid #ebeef5;
}

.review-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
}

.review-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.review-content {
  margin: 12px 0;
  color: #606266;
  line-height: 1.6;
  white-space: pre-wrap;
}

.review-date,
.review-count {
  color: #909399;
  font-size: 13px;
}

@media (max-width: 600px) {
  .personal-page {
    padding: 20px 12px;
  }

  .page-header {
    align-items: flex-start;
  }

  .recent-book {
    flex-wrap: wrap;
  }
}
</style>
