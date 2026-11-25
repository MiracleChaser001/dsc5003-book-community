
<template>
  <div class="personal-page">
    <h1>Personal Center</h1>

    <!-- User Profile -->
    <el-card class="profile-card">
      <div class="profile-header">
        <el-avatar :size="70">G</el-avatar>

        <div>
          <h2>{{ user.username }}</h2>
          <p>{{ user.email }}</p>
        </div>
      </div>

      <el-divider />

      <p><strong>Username:</strong> {{ user.username }}</p>
      <p><strong>Email:</strong> {{ user.email }}</p>
      <p><strong>Membership:</strong> {{ user.membership }}</p>
    </el-card>

    <!-- Reading Statistics -->
    <el-card class="stats-card">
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
            <p>Reading</p>
          </div>
        </el-col>

        <el-col :xs="24" :sm="8">
          <div class="stat-item">
            <h3>{{ statistics.read }}</h3>
            <p>Finished</p>
          </div>
        </el-col>
      </el-row>
    </el-card>

    <!-- Recent Books -->
    <el-card class="recent-card">
      <h2>My Recent Books</h2>

      <div
        v-for="book in recentBooks"
        :key="book.id"
        class="recent-book"
      >
        <div>
          <strong>{{ book.title }}</strong>
          <p>{{ book.author }}</p>
        </div>

        <el-tag :type="book.tagType">
          {{ book.status }}
        </el-tag>
      </div>
    </el-card>

    <!-- My Reviews -->
    <el-card class="reviews-card">
      <h2>My Reviews</h2>

      <div
        v-for="review in myReviews"
        :key="review.id"
        class="my-review"
      >
        <strong>{{ review.book }}</strong>

        <el-rate
          :model-value="review.rating"
          disabled
        />

        <p>{{ review.content }}</p>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref } from 'vue'

// Mock user information
const user = ref({
  username: 'Guest',
  email: 'guest@example.com',
  membership: 'Standard Member'
})

// Mock reading statistics
const statistics = ref({
  want: 1,
  reading: 1,
  read: 1
})

// Mock recent books
const recentBooks = ref([
  {
    id: 1,
    title: 'The Great Gatsby',
    author: 'F. Scott Fitzgerald',
    status: 'Want to Read',
    tagType: 'info'
  },
  {
    id: 2,
    title: '1984',
    author: 'George Orwell',
    status: 'Reading',
    tagType: 'warning'
  },
  {
    id: 3,
    title: 'Pride and Prejudice',
    author: 'Jane Austen',
    status: 'Finished',
    tagType: 'success'
  }
])

// Mock user reviews
const myReviews = ref([
  {
    id: 1,
    book: 'The Great Gatsby',
    rating: 5,
    content: 'This is a great book!'
  },
  {
    id: 2,
    book: '1984',
    rating: 4,
    content: 'An interesting and thought-provoking novel.'
  }
])
</script>

<style scoped>
.personal-page {
  padding: 40px;
}

.profile-card,
.stats-card,
.recent-card,
.reviews-card {
  margin-top: 20px;
}

.profile-header {
  display: flex;
  align-items: center;
  gap: 20px;
}

.profile-header h2 {
  margin-bottom: 8px;
}

.profile-header p {
  color: #909399;
}

.stat-item {
  text-align: center;
  padding: 20px 0;
}

.stat-item h3 {
  font-size: 30px;
  color: #409eff;
  margin-bottom: 8px;
}

.stat-item p {
  color: #606266;
}

.recent-book {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 15px 0;
  border-bottom: 1px solid #ebeef5;
}

.recent-book p {
  color: #909399;
  margin-top: 5px;
}

.my-review {
  padding: 15px 0;
  border-bottom: 1px solid #ebeef5;
}

.my-review p {
  color: #606266;
  margin-top: 10px;
}
</style>
