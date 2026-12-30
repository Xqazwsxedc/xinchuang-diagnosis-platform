<template>
  <el-descriptions :column="1" border>
    <el-descriptions-item label="任务名称">{{ task.taskName }}</el-descriptions-item>
    <el-descriptions-item label="创建者">{{ task.creatorName || '-' }}</el-descriptions-item>
    <el-descriptions-item label="优化对象">{{ task.targetNameSnapshot || '-' }}</el-descriptions-item>
    <el-descriptions-item label="AI优化模型">{{ formatOptimizationModelText(task.modelNameSnapshot) || '-' }}</el-descriptions-item>
    <el-descriptions-item label="任务次数 / 优化建议数量">
      {{ task.executionCount ?? 0 }} / {{ task.resultCount ?? 0 }}
    </el-descriptions-item>
    <el-descriptions-item label="上一次检测时间">{{ formatTime(task.lastExecTime) }}</el-descriptions-item>
  </el-descriptions>

  <el-tabs v-model="activeTab" class="detail-tabs">
    <el-tab-pane label="任务次数列表" name="executions">
      <el-empty v-if="executions.failed" description="执行记录加载失败">
        <el-button @click="loadExecutions">重试</el-button>
      </el-empty>
      <el-table class="ai-module-table"
        v-else
        v-loading="executions.loading"
        :data="executions.records"
        row-key="id"
        size="small"
        :empty-text="executions.loading ? '正在加载执行记录' : '暂无执行记录'"
      >
        <el-table-column prop="executionStatus" label="状态" width="90" />
        <el-table-column label="开始时间" min-width="145">
          <template #default="{ row }">{{ formatTime(row.startTime) }}</template>
        </el-table-column>
        <el-table-column label="结束时间" min-width="145">
          <template #default="{ row }">{{ formatTime(row.endTime) }}</template>
        </el-table-column>
        <el-table-column label="结果数" width="70">
          <template #default="{ row }">{{ row.resultCount ?? 0 }}</template>
        </el-table-column>
        <el-table-column prop="errorMessage" label="失败原因" min-width="110" show-overflow-tooltip>
          <template #default="{ row }">{{ formatOptimizationModelText(row.errorMessage) }}</template>
        </el-table-column>
      </el-table>
      <el-pagination
        v-if="!executions.failed && executions.total > pageSize"
        v-model:current-page="executions.pageNo"
        class="detail-pagination"
        size="small"
        layout="total, prev, pager, next"
        :total="executions.total"
        :page-size="pageSize"
        :disabled="executions.loading"
        @current-change="loadExecutions"
      />
    </el-tab-pane>
    <el-tab-pane v-if="canViewReports" label="优化建议列表" name="reports">
      <el-empty v-if="reports.failed" description="优化建议加载失败">
        <el-button @click="loadReports">重试</el-button>
      </el-empty>
      <el-table class="ai-module-table"
        v-else
        v-loading="reports.loading"
        :data="reports.records"
        row-key="id"
        size="small"
        :empty-text="reports.loading ? '正在加载优化建议' : '暂无优化建议'"
      >
        <el-table-column prop="reportCode" label="建议编号" min-width="125" show-overflow-tooltip />
        <el-table-column prop="optimizationProblem" label="优化问题" min-width="130" show-overflow-tooltip />
        <el-table-column label="创建时间" min-width="145">
          <template #default="{ row }">{{ formatTime(row.createdAt) }}</template>
        </el-table-column>
        <el-table-column label="处理状态" width="85">
          <template #default="{ row }">{{ reportStatus[row.processStatus as ProcessStatus] || row.processStatus }}</template>
        </el-table-column>
        <el-table-column v-if="canOpenReportPage" label="操作" width="65">
          <template #default="{ row }">
            <el-button
              type="primary"
              link
              @click="router.push({ name: 'OptimizationSuggestion', query: { reportId: row.id } })"
            >查看</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination
        v-if="!reports.failed && reports.total > pageSize"
        v-model:current-page="reports.pageNo"
        class="detail-pagination"
        size="small"
        layout="total, prev, pager, next"
        :total="reports.total"
        :page-size="pageSize"
        :disabled="reports.loading"
        @current-change="loadReports"
      />
    </el-tab-pane>
  </el-tabs>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import type { PageResult } from '@/api/http'
import {
  getOptimizationReports,
  getTaskExecutions,
  type AiTaskItem,
  type OptimizationReportItem,
  type ProcessStatus,
  type TaskExecRecordItem
} from '@/api/modules/ai'
import { useUserStore } from '@/stores/user'
import { formatOptimizationModelText } from './optimizationModelDisplay'

const { task } = defineProps<{ task: AiTaskItem }>()
const router = useRouter()
const userStore = useUserStore()
const canViewReports = computed(() => userStore.hasPermission('ai:optimization:view'))
const canOpenReportPage = computed(() => userStore.hasPermission('performance:suggestion:view'))
const activeTab = ref<'executions' | 'reports'>('executions')
const pageSize = 10
const reportStatus: Record<ProcessStatus, string> = {
  PENDING: '未核对',
  CONFIRMED: '确认',
  FALSE_POSITIVE: '误报',
  CLOSED: '已关闭'
}

interface DetailPage<T> {
  records: T[]
  pageNo: number
  total: number
  loading: boolean
  failed: boolean
}

const executions = reactive<DetailPage<TaskExecRecordItem>>({
  records: [], pageNo: 1, total: 0, loading: false, failed: false
})
const reports = reactive<DetailPage<OptimizationReportItem>>({
  records: [], pageNo: 1, total: 0, loading: false, failed: false
})

function formatTime(value?: string) {
  return value ? value.replace('T', ' ').slice(0, 19) : '-'
}

async function loadPage<T>(state: DetailPage<T>, fetchPage: () => Promise<PageResult<T>>) {
  if (state.loading) return
  state.loading = true
  state.failed = false
  try {
    const page = await fetchPage()
    state.records = page.records
    state.total = page.total
  } catch {
    state.failed = true
  } finally {
    state.loading = false
  }
}

function loadExecutions() {
  return loadPage(executions, () => getTaskExecutions({
    taskId: task.id,
    taskType: 'PERFORMANCE_OPTIMIZATION',
    pageNo: executions.pageNo,
    pageSize
  }))
}

function loadReports() {
  return loadPage(reports, () => getOptimizationReports({
    taskId: task.id,
    pageNo: reports.pageNo,
    pageSize
  }))
}

onMounted(loadExecutions)
watch(activeTab, (tab) => {
  if (tab === 'reports' && canViewReports.value) void loadReports()
})
</script>

<style scoped>
.detail-tabs {
  margin-top: 16px;
}

.detail-pagination {
  justify-content: flex-end;
  padding-top: 12px;
}
</style>
