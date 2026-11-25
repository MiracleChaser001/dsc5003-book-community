
import { createRouter, createWebHistory } from 'vue-router'

import LoginView from '../views/LoginView.vue'
import HomeView from '../views/HomeView.vue'
import BookDetailView from '../views/BookDetailView.vue'
import ShelfView from '../views/ShelfView.vue'
import PersonalCenterView from '../views/PersonalCenterView.vue'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: LoginView
  },
  {
    path: '/',
    name: 'Home',
    component: HomeView
  },
  {
    path: '/books/:id',
    name: 'BookDetail',
    component: BookDetailView
  },
  {
    path: '/shelf',
    name: 'Shelf',
    component: ShelfView
  },
  {
    path: '/me',
    name: 'PersonalCenter',
    component: PersonalCenterView
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

export default router
