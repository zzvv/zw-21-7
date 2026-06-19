<template>
  <div>
    <div class="toolbar">
      <el-button type="primary" @click="openDialog()">报名登记</el-button>
      <el-select v-model="filterStatus" placeholder="状态筛选" clearable style="width: 140px; margin-left: 12px;">
        <el-option label="进行中" value="active" />
        <el-option label="已完成" value="completed" />
        <el-option label="已取消" value="cancelled" />
      </el-select>
    </div>
    <el-table :data="filteredList" size="small" border>
      <el-table-column prop="student.name" label="学员" />
      <el-table-column prop="course.name" label="课程" />
      <el-table-column prop="course.instrument" label="科目" width="80" />
      <el-table-column prop="schedule.teacher.name" label="教师" width="100" />
      <el-table-column label="报名方式" width="100">
        <template #default="{ row }">
          <el-tag v-if="row.package_purchase_id" size="small" type="success">课程包</el-tag>
          <el-tag v-else size="small" type="info">普通</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="total_lessons" label="总课时" width="90" />
      <el-table-column prop="used_lessons" label="已用课时" width="90" />
      <el-table-column label="剩余" width="90">
        <template #default="{ row }">
          <span :class="{ 'text-warning': (row.total_lessons - row.used_lessons) <= 2 }">{{ row.total_lessons - row.used_lessons }}</span>
        </template>
      </el-table-column>
      <el-table-column label="套餐余额" width="110">
        <template #default="{ row }">
          <template v-if="row.package_purchase">
            <span :class="{ 'text-warning': (row.package_purchase.total_lessons - row.package_purchase.used_lessons) <= 2 }">
              {{ row.package_purchase.total_lessons - row.package_purchase.used_lessons }}次
            </span>
          </template>
          <span v-else>-</span>
        </template>
      </el-table-column>
      <el-table-column prop="amount" label="金额" width="100">
        <template #default="{ row }">¥{{ row.amount }}</template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="statusType(row.status)" size="small">{{ statusText(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="180">
        <template #default="{ row }">
          <el-button v-if="row.status === 'active'" size="small" text type="primary" @click="consume(row.id)">扣课</el-button>
          <el-button v-if="row.status === 'active'" size="small" text type="danger" @click="cancel(row.id)">取消</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialogVisible" title="报名登记" width="520px">
      <el-form :model="form" label-width="100px">
        <el-form-item label="报名方式">
          <el-radio-group v-model="form.enroll_type" @change="onEnrollTypeChange">
            <el-radio label="normal">普通报名</el-radio>
            <el-radio label="package">课程包报名</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="学员">
          <el-select v-model="form.student_id" filterable style="width: 100%" @change="onStudentChange">
            <el-option v-for="s in students" :key="s.id" :label="s.name" :value="s.id" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="form.enroll_type === 'package'" label="可用套餐">
          <el-select v-model="form.package_purchase_id" style="width: 100%" placeholder="请先选择课程">
            <el-option v-for="p in studentPackages" :key="p.id" :label="p.package.name + ' (剩余' + (p.total_lessons - p.used_lessons) + '次)'" :value="p.id" />
          </el-select>
          <div v-if="studentPackages.length === 0 && form.student_id && form.course_id" style="color: #909399; font-size: 12px; margin-top: 4px;">
            该学员没有匹配该科目的有效套餐
          </div>
        </el-form-item>
        <el-form-item label="课程">
          <el-select v-model="form.course_id" style="width: 100%" @change="onCourseChange">
            <el-option v-for="c in courses" :key="c.id" :label="c.name + ' (' + c.instrument + ')'" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="排课时间">
          <el-select v-model="form.schedule_id" style="width: 100%">
            <el-option v-for="s in filteredSchedules" :key="s.id" :label="weekdayText(s.weekday) + ' ' + s.start_time + '-' + s.end_time + ' ' + s.teacher?.name" :value="s.id" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="form.enroll_type === 'normal'" label="总课时"><el-input v-model="form.total_lessons" type="number" /></el-form-item>
        <el-form-item v-if="form.enroll_type === 'package'" label="使用课时">
          <el-input v-model="form.total_lessons" type="number" />
          <div v-if="selectedPackage" style="color: #909399; font-size: 12px; margin-top: 4px;">
            套餐剩余 {{ selectedPackage.total_lessons - selectedPackage.used_lessons }} 课时
          </div>
        </el-form-item>
        <el-form-item label="金额"><el-input v-model="form.amount" type="number" /></el-form-item>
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
import { listEnrollments, createEnrollment, consumeLesson, cancelEnrollment } from '../api/enrollment.js'
import { listStudents } from '../api/student.js'
import { listCourses } from '../api/course.js'
import { listSchedules } from '../api/schedule.js'
import { getStudentPackages } from '../api/package.js'

const list = ref([])
const students = ref([])
const courses = ref([])
const schedules = ref([])
const studentPackages = ref([])
const filterStatus = ref('')
const dialogVisible = ref(false)
const form = ref({})

const filteredList = computed(() => {
  if (!filterStatus.value) return list.value
  return list.value.filter(e => e.status === filterStatus.value)
})

const filteredSchedules = computed(() => {
  if (!form.value.course_id) return schedules.value
  return schedules.value.filter(s => s.course_id === form.value.course_id && s.is_active)
})

const selectedCourse = computed(() => {
  if (!form.value.course_id) return null
  return courses.value.find(c => c.id === form.value.course_id)
})

const selectedPackage = computed(() => {
  if (!form.value.package_purchase_id) return null
  return studentPackages.value.find(p => p.id === form.value.package_purchase_id)
})

function weekdayText(w) {
  const map = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
  return map[w] || w
}
function statusText(s) {
  const map = { active: '进行中', completed: '已完成', cancelled: '已取消' }
  return map[s] || s
}
function statusType(s) {
  const map = { active: 'primary', completed: 'success', cancelled: 'info' }
  return map[s] || 'info'
}

async function load() {
  list.value = await listEnrollments()
  students.value = await listStudents()
  courses.value = await listCourses()
  schedules.value = await listSchedules()
}

async function onEnrollTypeChange() {
  studentPackages.value = []
  delete form.value.package_purchase_id
  if (form.value.enroll_type === 'package') {
    await loadStudentPackages()
  }
}

async function onStudentChange() {
  if (form.value.enroll_type === 'package') {
    await loadStudentPackages()
  }
}

async function onCourseChange() {
  if (form.value.enroll_type === 'package') {
    await loadStudentPackages()
  }
}

async function loadStudentPackages() {
  if (!form.value.student_id) {
    studentPackages.value = []
    return
  }
  const instrument = selectedCourse.value?.instrument
  studentPackages.value = await getStudentPackages(form.value.student_id, instrument)
}

function openDialog() {
  form.value = { enroll_type: 'normal', total_lessons: 12, amount: 0 }
  studentPackages.value = []
  dialogVisible.value = true
}

async function submit() {
  const data = { ...form.value }
  delete data.enroll_type
  try {
    await createEnrollment(data)
    dialogVisible.value = false
    await load()
    ElMessage.success('报名成功')
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '报名失败')
  }
}

async function consume(id) {
  await ElMessageBox.confirm('确认扣除一节课时？', '提示', { type: 'warning' })
  try {
    const res = await consumeLesson(id)
    let msg = res.message
    if (res.package_alert) msg += '（课程包剩余课时不足，请提醒续费）'
    ElMessage.success(msg)
    await load()
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '扣课失败')
  }
}

async function cancel(id) {
  await ElMessageBox.confirm('确认取消该报名？', '提示', { type: 'warning' })
  await cancelEnrollment(id)
  await load()
}

onMounted(load)
</script>

<style scoped>
.toolbar { margin-bottom: 12px; }
.text-warning { color: #f59e0b; font-weight: bold; }
</style>
