
<template>
  <div class="login-page">
    <el-card class="login-card">
      <h1>Book Community</h1>
      <p class="subtitle">Welcome to our book community!</p>

      <el-tabs v-model="activeTab" stretch>
        <el-tab-pane label="Login" name="login" />
        <el-tab-pane label="Register" name="register" />
      </el-tabs>

      <!-- Login -->
      <el-form
        v-if="activeTab === 'login'"
        ref="loginFormRef"
        :model="loginForm"
        :rules="loginRules"
        label-position="top"
        @submit.prevent="handleLogin"
      >
        <el-form-item label="Username" prop="username">
          <el-input
            v-model="loginForm.username"
            placeholder="Enter your username"
          />
        </el-form-item>

        <el-form-item label="Password" prop="password">
          <el-input
            v-model="loginForm.password"
            type="password"
            placeholder="Enter your password"
            show-password
            @keyup.enter="handleLogin"
          />
        </el-form-item>

        <el-button
          type="primary"
          class="submit-button"
          :loading="loginLoading"
          @click="handleLogin"
        >
          Login
        </el-button>
      </el-form>

      <!-- Register -->
      <el-form
        v-else
        ref="registerFormRef"
        :model="registerForm"
        :rules="registerRules"
        label-position="top"
        @submit.prevent="handleRegister"
      >
        <el-form-item label="Username" prop="username">
          <el-input
            v-model="registerForm.username"
            placeholder="Choose a username"
          />
        </el-form-item>

        <el-form-item label="Email" prop="email">
          <el-input
            v-model="registerForm.email"
            placeholder="Enter your email"
          />
        </el-form-item>

        <el-form-item label="Password" prop="password">
          <el-input
            v-model="registerForm.password"
            type="password"
            placeholder="Create a password"
            show-password
          />
        </el-form-item>

        <el-form-item label="Confirm Password" prop="confirmPassword">
          <el-input
            v-model="registerForm.confirmPassword"
            type="password"
            placeholder="Confirm your password"
            show-password
          />
        </el-form-item>

        <el-button
          type="primary"
          class="submit-button"
          :loading="registerLoading"
          @click="handleRegister"
        >
          Create Account
        </el-button>
      </el-form>
    </el-card>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import axios from 'axios'
import { ElMessage } from 'element-plus'

const router = useRouter()
const route = useRoute()

const api = axios.create({
  baseURL: '/api',
  withCredentials: true
})

const activeTab = ref('login')
const loginFormRef = ref(null)
const registerFormRef = ref(null)

const loginLoading = ref(false)
const registerLoading = ref(false)

const loginForm = ref({
  username: '',
  password: ''
})

const registerForm = ref({
  username: '',
  email: '',
  password: '',
  confirmPassword: ''
})

const loginRules = {
  username: [
    { required: true, message: 'Please enter your username', trigger: 'blur' }
  ],
  password: [
    { required: true, message: 'Please enter your password', trigger: 'blur' }
  ]
}

const validateConfirmPassword = (rule, value, callback) => {
  if (value !== registerForm.value.password) {
    callback(new Error('Passwords do not match'))
  } else {
    callback()
  }
}

const registerRules = {
  username: [
    { required: true, message: 'Please enter a username', trigger: 'blur' }
  ],
  email: [
    { required: true, message: 'Please enter your email', trigger: 'blur' },
    { type: 'email', message: 'Please enter a valid email', trigger: 'blur' }
  ],
  password: [
    { required: true, message: 'Please create a password', trigger: 'blur' },
    { min: 6, message: 'Password must be at least 6 characters', trigger: 'blur' }
  ],
  confirmPassword: [
    { required: true, message: 'Please confirm your password', trigger: 'blur' },
    { validator: validateConfirmPassword, trigger: 'blur' }
  ]
}

function getErrorMessage(error) {
  const data = error.response?.data

  return (
    data?.message ||
    data?.error?.message ||
    (typeof data?.error === 'string' ? data.error : null) ||
    error.message ||
    'Something went wrong. Please try again.'
  )
}

async function handleLogin() {
  if (loginLoading.value) return

  try {
    const valid = await loginFormRef.value.validate()
    if (!valid) return

    loginLoading.value = true

    await api.post('/auth/login', {
      username: loginForm.value.username.trim(),
      password: loginForm.value.password
    })

    ElMessage.success('Login successful!')

    const redirect = route.query.redirect
    const target =
      typeof redirect === 'string' && redirect.startsWith('/')
        ? redirect
        : '/'

    await router.push(target)
  } catch (error) {
    if (error?.response) {
      ElMessage.error(getErrorMessage(error))
    }
  } finally {
    loginLoading.value = false
  }
}

async function handleRegister() {
  if (registerLoading.value) return

  try {
    const valid = await registerFormRef.value.validate()
    if (!valid) return

    registerLoading.value = true

    await api.post('/auth/register', {
      username: registerForm.value.username.trim(),
      email: registerForm.value.email.trim(),
      password: registerForm.value.password
    })

    ElMessage.success('Registration successful! Please log in.')

    loginForm.value.username = registerForm.value.username.trim()
    loginForm.value.password = ''

    registerForm.value = {
      username: '',
      email: '',
      password: '',
      confirmPassword: ''
    }

    activeTab.value = 'login'
  } catch (error) {
    ElMessage.error(getErrorMessage(error))
  } finally {
    registerLoading.value = false
  }
}
</script>

<style scoped>
.login-page {
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 70vh;
  padding: 30px 20px;
}

.login-card {
  width: 100%;
  max-width: 450px;
  padding: 20px;
}

.login-card h1 {
  text-align: center;
  margin-bottom: 10px;
}

.subtitle {
  text-align: center;
  color: #909399;
  margin-bottom: 25px;
}

.submit-button {
  width: 100%;
  margin-top: 10px;
}
</style>
