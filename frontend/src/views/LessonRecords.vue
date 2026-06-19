<template>
  <div>
    <div class="toolbar">
      <el-button type="primary" @click="openDialog()">记上课</el-button>
    </div>
    <el-table :data="list" size="small" border>
      <el-table-column prop="enrollment.student.name" label="学员" />
      <el-table-column prop="enrollment.course.name" label="课程" />
      <el-table-column prop="enrollment.course.instrument" label="科目" width="80" />
      <el-table-column prop="lesson_date" label="上课日期" width="110">
        <template #default="{ row }">{{ fmtDate(row.lesson_date) }}</template>
      </el-table-column>
      <el-table-column label="报名剩余课时" width="120">
        <template #default="{ row }">
          <span :class="{ 'text-warning': getEnrollmentRemaining(row.enrollment_id) <= 2 }">
            {{ getEnrollmentRemaining(row.enrollment_id) }}次
          </span>
        </template>
      </el-table-column>
      <el-table-column label="套餐余额" width="110">
        <template #default="{ row }">
          <template v-if="getPackageRemaining(row.enrollment_id) !== null">
            <span :class="{ 'text-warning': getPackageRemaining(row.enrollment_id) <= 2 }">
              {{ getPackageRemaining(row.enrollment_id) }}次
            </span>
          </template>
          <span v-else>-</span>
        </template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.status === 'attended' ? 'success' : 'danger'" size="small">{{ row.status === 'attended' ? '出勤' : '缺勤' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="扣课状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.lesson_deducted ? 'success' : 'info'" size="small">{{ row.lesson_deducted ? '已扣' : '未扣' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="content" label="上课内容" />
      <el-table-column prop="homework" label="作业" />
      <el-table-column label="操作" width="140">
        <template #default="{ row }">
          <el-button size="small" text @click="openDialog(row)">编辑</el-button>
          <el-button size="small" text type="danger" @click="remove(row.id)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialogVisible" :title="form.id ? '编辑上课记录' : '记上课'" width="520px">
      <el-form :model="form" label-width="100px">
        <el-form-item label="报名记录">
          <el-select v-model="form.enrollment_id" filterable style="width: 100%" @change="onEnrollmentChange">
            <el-option v-for="e in activeEnrollments" :key="e.id" :label="getEnrollmentLabel(e)" :value="e.id" />
          </el-select>
        </el-form-item>
        <div v-if="selectedEnrollment" style="padding: 0 0 12px 100px; font-size: 12px; color: #606266;">
          <span v-if="selectedEnrollment.package_purchase">
            套餐余额: <span :class="{ 'text-warning': getPackageRemaining(selectedEnrollment.id) <= 2 }">{{ getPackageRemaining(selectedEnrollment.id) }}</span>次 |
          </span>
          报名剩余: <span :class="{ 'text-warning': getEnrollmentRemaining(selectedEnrollment.id) <= 2 }">{{ getEnrollmentRemaining(selectedEnrollment.id) }}</span>次
        </div>
        <div v-if="selectedEnrollment && form.status === 'attended'" style="padding: 0 0 12px 100px; font-size: 12px; color: #f59e0b;">
          <i class="el-icon-warning" /> 保存出勤记录将自动扣减1课时
        </div>
        <div v-if="selectedEnrollment && form.status === 'absent' && form.lesson_deducted" style="padding: 0 0 12px 100px; font-size: 12px; color: #67c23a;">
          <i class="el-icon-success" /> 修改为缺勤将退还1课时
        </div>
        <el-form-item label="上课日期">
          <el-date-picker v-model="form.lesson_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="form.status" style="width: 100%">
            <el-option label="出勤" value="attended" />
            <el-option label="缺勤" value="absent" />
          </el-select>
        </el-form-item>
        <el-form-item label="上课内容"><el-input v-model="form.content" type="textarea" :rows="2" /></el-form-item>
        <el-form-item label="作业"><el-input v-model="form.homework" type="textarea" :rows="2" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { listLessonRecords, createLessonRecord, updateLessonRecord, deleteLessonRecord } from '../api/lessonRecord.js'
import { listEnrollments } from '../api/enrollment.js'

const list = ref([])
const enrollments = ref([])
const dialogVisible = ref(false)
const form = ref({})

const activeEnrollments = computed(() => {
  return enrollments.value.filter(e => e.status === 'active')
})

const selectedEnrollment = computed(() => {
  if (!form.value.enrollment_id) return null
  return enrollments.value.find(e => e.id === form.value.enrollment_id)
})

function fmtDate(d) {
  if (!d) return '-'
  return d.split('T')[0]
}

function getEnrollmentById(eid) {
  return enrollments.value.find(e => e.id === eid)
}

function getEnrollmentRemaining(eid) {
  const e = getEnrollmentById(eid)
  if (!e) return 0
  return e.total_lessons - e.used_lessons
}

function getPackageRemaining(eid) {
  const e = getEnrollmentById(eid)
  if (!e || !e.package_purchase) return null
  return e.package_purchase.total_lessons - e.package_purchase.used_lessons
}

function getEnrollmentLabel(e) {
  const remaining = e.total_lessons - e.used_lessons
  let label = `${e.student?.name} - ${e.course?.name}`
  if (e.package_purchase) {
    const pkgRemaining = e.package_purchase.total_lessons - e.package_purchase.used_lessons
    label += ` (套餐${pkgRemaining}次)`
  }
  label += ` (剩余${remaining}次)`
  return label
}

function onEnrollmentChange() {
}

async function load() {
  list.value = await listLessonRecords()
  enrollments.value = await listEnrollments()
}

function openDialog(row = null) {
  form.value = row ? { ...row } : { status: 'attended', lesson_deducted: false }
  dialogVisible.value = true
}

async function submit() {
  const data = { ...form.value }
  try {
    let result
    if (data.id) {
      result = await updateLessonRecord(data.id, data)
    } else {
      result = await createLessonRecord(data)
    }
    dialogVisible.value = false
    await load()
    
    showOperationResult(result)
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '保存失败')
  }
}

async function remove(id) {
  await ElMessageBox.confirm('确认删除该记录？如果是出勤记录，将退还1课时。', '提示', { type: 'warning' })
  try {
    const result = await deleteLessonRecord(id)
    await load()
    showOperationResult(result)
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '删除失败')
  }
}

function showOperationResult(result) {
  const operation = result.operation || ''
  let msg = ''
  
  if (operation === 'deduct') {
    msg = '出勤记录已保存，已扣减1课时'
    
    if (result.package_alert) {
      msg += '（课程包剩余' + result.package_remaining + '次，请提醒家长续费）'
    } else if (result.enrollment_alert) {
      msg += '（报名剩余' + result.enrollment_remaining + '次，请提醒续费）'
    }
    
    ElMessage.success(msg)
  } else if (operation === 'refund') {
    msg = '已退还1课时'
    
    if (result.package_remaining !== null) {
      msg += '，套餐剩余' + result.package_remaining + '次'
    }
    if (result.enrollment_remaining !== null) {
      msg += '，报名剩余' + result.enrollment_remaining + '次'
    }
    
    ElMessage.success(msg)
  } else if (operation === 'delete') {
    ElMessage.success('记录已删除')
  } else {
    ElMessage.success('保存成功')
  }
}

onMounted(load)
</script>

<style scoped>
.toolbar { margin-bottom: 12px; }
.text-warning { color: #f59e0b; font-weight: bold; }
</style>
