
<template>
  <div class="home-page">
    <h1>Book Community</h1>
    <p>Discover your next favorite book.</p>

    <!-- Search, Filter and Sort -->
    <div class="filter-area">
      <el-input
        v-model="searchText"
        placeholder="Search by book title..."
        clearable
      />

      <el-input
        v-model="selectedYear"
        placeholder="Filter by year"
        clearable
        type="number"
        :min="1450"
        :max="2100"
      />

      <el-select v-model="sortOption" placeholder="Sort books">
        <el-option label="Newest First" value="year_desc" />
        <el-option label="Highest Rating" value="rating_desc" />
        <el-option label="Title A-Z" value="title_asc" />
      </el-select>
    </div>

    <!-- Loading -->
    <div v-if="loading" class="loading">
      Loading books...
    </div>

    <!-- Error -->
    <el-alert
      v-if="error"
      :title="error"
      type="error"
      show-icon
      :closable="false"
    />

    <!-- Book List -->
    <el-row v-if="!loading && !error" :gutter="20">
      <el-col
        v-for="book in books"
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

          <h3>{{ book.title }}</h3>

          <p>Publisher: {{ book.publisher_name || 'Unknown' }}</p>

          <p>
            Year:
            {{ book.publish_year ?? 'Unknown' }}
          </p>

          <p>Rating: ⭐ {{ book.avg_rating }}</p>

          <p>Reviews: {{ book.review_count }}</p>

          <el-button
            type="primary"
            @click="goToBook(book.book_id)"
          >
            View Details
          </el-button>
        </el-card>
      </el-col>
    </el-row>

    <!-- Empty Result -->
    <el-empty
      v-if="!loading && !error && books.length === 0"
      description="No books found."
    />

    <!-- Total and Pagination -->
    <div v-if="!loading && !error && total > 0" class="pagination">
      <p>Total books: {{ total }}</p>

      <el-pagination
        v-model:current-page="currentPage"
        :page-size="pageSize"
        :total="total"
        layout="prev, pager, next, jumper"
      />
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import axios from 'axios'
import BookCover from '../components/BookCover.vue'

const router = useRouter()

// Search and filter settings
const searchText = ref('')
const selectedYear = ref('')
const sortOption = ref('year_desc')

// Books from backend
const books = ref([])
const total = ref(0)

// Pagination
const currentPage = ref(1)
const pageSize = 12

// Loading and error states
const loading = ref(false)
const error = ref('')

// Prevent older requests from overwriting newer results
let requestId = 0

// Fetch books from Flask API
async function fetchBooks() {
  const currentRequest = ++requestId

  const params = {
    page: currentPage.value,
    page_size: pageSize,
    sort: sortOption.value
  }

  const keyword = searchText.value.trim()

  if (keyword) {
    params.q = keyword
  }

  const year = selectedYear.value.trim()

  if (year) {
    if (!/^\d{4}$/.test(year) || Number(year) < 1450 || Number(year) > 2100) {
      books.value = []
      total.value = 0
      error.value = 'Please enter a valid year between 1450 and 2100.'
      loading.value = false
      return
    }

    params.year = Number(year)
  }

  loading.value = true
  error.value = ''

  try {
    const response = await axios.get('/api/books', { params })

    if (currentRequest !== requestId) return

    books.value = response.data.items
    total.value = response.data.total
  } catch (err) {
    if (currentRequest !== requestId) return

    console.error('Failed to load books:', err)

    error.value =
      err.response?.data?.message ||
      'Failed to load books. Please check the backend server.'
  } finally {
    if (currentRequest === requestId) {
      loading.value = false
    }
  }
}

// Refresh data when filters, sorting or page changes
watch(
  [searchText, selectedYear, sortOption],
  () => {
    currentPage.value = 1
    fetchBooks()
  }
)

watch(currentPage, () => {
  fetchBooks()
})

// Load books when the component is first displayed
fetchBooks()

// Navigate to book details
function goToBook(id) {
  router.push(`/books/${id}`)
}
</script>

<style scoped>
.home-page {
  padding: 30px;
}

.filter-area {
  display: flex;
  gap: 15px;
  margin: 25px 0;
  max-width: 900px;
}

.filter-area .el-input {
  flex: 1;
  min-width: 200px;
}

.filter-area .el-select {
  width: 180px;
}

.book-card {
  margin-bottom: 20px;
  min-height: 320px;
}

.book-cover {
  display: block;
  width: 100%;
  height: 180px;
  object-fit: contain;
  margin-bottom: 12px;
}

.book-card h3 {
  color: #303133;
}

.book-card p {
  color: #606266;
}

.pagination {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  margin-top: 25px;
}

.loading {
  text-align: center;
  padding: 40px;
  color: #606266;
}

@media (max-width: 768px) {
  .home-page {
    padding: 15px;
  }

  .filter-area {
    flex-direction: column;
  }

  .filter-area .el-select {
    width: 100%;
  }
}
</style>
