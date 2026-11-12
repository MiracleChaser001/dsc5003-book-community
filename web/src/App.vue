<template>
  <el-container class="page">
    <el-header>
      <h1>Book Community</h1>
    </el-header>
    <el-main>
      <el-alert
        type="success"
        title="Frontend scaffold is running"
        description="Environment is ready. Pages are built here against docs/api-contract.md (owner: R5)."
        :closable="false"
        show-icon
      />
    </el-main>
  </el-container>
</template>

<style>
.page {
  font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
  padding: 24px;
}
h1 {
  font-size: 20px;
  margin: 0 0 8px;
}
</style>
