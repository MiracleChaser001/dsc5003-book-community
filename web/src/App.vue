
<template>
  <el-container class="app-container">
    <el-header class="header">
      <div class="logo" @click="$router.push('/')">
        📚 Book Community
      </div>

      <el-menu
        mode="horizontal"
        :router="true"
        :default-active="$route?.path || '/'"
        class="nav-menu"
      >
        <el-menu-item index="/">Home</el-menu-item>
        <el-menu-item index="/shelf">My Shelf</el-menu-item>
        <el-menu-item index="/me">Personal Center</el-menu-item>
        <el-menu-item index="/login">Login</el-menu-item>
      </el-menu>
    </el-header>

    <el-main class="main-content">
      <router-view />
    </el-main>
  </el-container>
</template>

<script setup>
</script>

<style>
* {
  box-sizing: border-box;
}

body {
  margin: 0;
  font-family: Arial, Helvetica, sans-serif;
}

.app-container {
  min-height: 100vh;
}

.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid #eee;
  background: white;
}

.logo {
  font-size: 20px;
  font-weight: bold;
  cursor: pointer;
}

.nav-menu {
  border-bottom: none !important;
}

.main-content {
  padding: 20px;
}
</style>

