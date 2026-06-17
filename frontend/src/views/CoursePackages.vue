<template>
  <div>
    <el-tabs v-model="activeTab" @tab-change="load">
      <el-tab-pane label="课程包管理" name="packages">
        <div class="toolbar">
          <el-button type="primary" @click="openPackageDialog()">新增课程包</el-button>
          <el-select v-model="filterActive" placeholder="状态筛选" clearable style="width: 140px; margin-left: 12px;">
            <el-option label="启用" :value="true" />
            <el-option label="禁用" :value="false" />
          </el-select>
        </div>
        <el-table :data="packages" size="small" border>
          <el-table-column prop="name" label="套餐名称" />
          <el-table-column prop="description" label="描述" />
          <el-table-column label="课时" width="140">
            <template #default="{ row }">{{ row.base_lessons }}送{{ row.bonus_lessons }}=共{{ row.total_lessons }}次</template>
          </el-table-column>
          <el-table-column prop="price" label="价格" width="100">
            <template #default="{ row }">¥{{ row.price }}</template>
          </el-table-column>
          <el-table-column prop="valid_days" label="有效期" width="100">
            <template #default="{ row }">{{ row.valid_days }}天</template>
          </el-table-column>
          <el-table-column prop="instruments" label="适用科目" />
          <el-table-column prop="is_active" label="状态" width="90">
            <template #default="{ row }">
              <el-tag :type="row.is_active ? 'success' : 'info'" size="small">{{ row.is_active ? '启用' : '禁用' }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="180">
            <template #default="{ row }">
              <el-button size="small" text @click="openPackageDialog(row)">编辑</el-button>
              <el-button size="small" text :type="row.is_active ? 'danger' : 'success'" @click="togglePackage(row)">{{ row.is_active ? '禁用' : '启用' }}</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>
      <el-tab-pane label="套餐购买记录" name="purchases">
        <div class="toolbar">
          <el-button type="primary" @click="openPurchaseDialog()">购买套餐</el-button>
          <el-select v-model="purchaseFilterStatus" placeholder="状态筛选" clearable style="width: 140px; margin-left: 12px;">
            <el-option label="进行中" value="active" />
            <el-option label="已完成" value="completed" />
            <el-option label="已过期" value="expired" />
          </el-select>
        </div>
        <el-table :data="purchases" size="small" border>
          <el-table-column prop="student.name" label="学员" />
          <el-table-column prop="package.name" label="套餐" />
          <el-table-column prop="total_lessons" label="总课时" width="90" />
          <el-table-column prop="used_lessons" label="已用" width="80" />
          <el-table-column label="剩余" width="80">
            <template #default="{ row }">
              <span :class="{ 'text-warning': (row.total_lessons - row.used_lessons) <= 2 }">{{ row.total_lessons - row.used_lessons }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="amount" label="金额" width="100">
            <template #default="{ row }">¥{{ row.amount }}</template>
          </el-table-column>
          <el-table-column prop="start_date" label="开始日期" width="110">
            <template #default="{ row }">{{ fmtDate(row.start_date) }}</template>
          </el-table-column>
          <el-table-column prop="end_date" label="到期日期" width="110">
            <template #default="{ row }">
              <span :class="{ 'text-warning': isExpiring(row.end_date) }">{{ fmtDate(row.end_date) }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="status" label="状态" width="90">
            <template #default="{ row }">
              <el-tag :type="purchaseStatusType(row.status)" size="small">{{ purchaseStatusText(row.status) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="120">
            <template #default="{ row }">
              <el-button v-if="row.status === 'active'" size="small" text type="primary" @click="consume(row.id)">扣课</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>
    </el-tabs>

    <el-dialog v-model="packageDialogVisible" :title="packageForm.id ? '编辑课程包' : '新增课程包'" width="520px">
      <el-form :model="packageForm" label-width="100px">
        <el-form-item label="套餐名称"><el-input v-model="packageForm.name" /></el-form-item>
        <el-form-item label="描述"><el-input v-model="packageForm.description" type="textarea" :rows="2" /></el-form-item>
        <el-form-item label="基础课时"><el-input v-model="packageForm.base_lessons" type="number" /></el-form-item>
        <el-form-item label="赠送课时"><el-input v-model="packageForm.bonus_lessons" type="number" /></el-form-item>
        <el-form-item label="价格"><el-input v-model="packageForm.price" type="number" /></el-form-item>
        <el-form-item label="有效期（天）"><el-input v-model="packageForm.valid_days" type="number" /></el-form-item>
        <el-form-item label="适用科目">
          <el-input v-model="packageForm.instruments" placeholder="如：钢琴,小提琴,吉他" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="packageDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitPackage">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="purchaseDialogVisible" title="购买套餐" width="480px">
      <el-form :model="purchaseForm" label-width="100px">
        <el-form-item label="学员">
          <el-select v-model="purchaseForm.student_id" filterable style="width: 100%">
            <el-option v-for="s in students" :key="s.id" :label="s.name" :value="s.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="套餐">
          <el-select v-model="purchaseForm.package_id" style="width: 100%">
            <el-option v-for="p in activePackages" :key="p.id" :label="p.name + ' (' + p.total_lessons + '课时 ¥' + p.price + ')'" :value="p.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="实付金额"><el-input v-model="purchaseForm.amount" type="number" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="purchaseDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitPurchase">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { listPackages, createPackage, updatePackage, deletePackage, listPurchases, purchasePackage, consumePackage } from '../api/package.js'
import { listStudents } from '../api/student.js'

const activeTab = ref('packages')
const packages = ref([])
const purchases = ref([])
const students = ref([])
const filterActive = ref('')
const purchaseFilterStatus = ref('')
const packageDialogVisible = ref(false)
const purchaseDialogVisible = ref(false)
const packageForm = ref({})
const purchaseForm = ref({})

const activePackages = computed(() => packages.value.filter(p => p.is_active))

const filteredPackages = computed(() => {
  if (filterActive.value === '') return packages.value
  return packages.value.filter(p => p.is_active === (filterActive.value === 'true'))
})

function fmtDate(d) {
  if (!d) return '-'
  return d.split('T')[0]
}

function isExpiring(endDate) {
  if (!endDate) return false
  const end = new Date(endDate)
  const now = new Date()
  const diff = (end - now) / (1000 * 60 * 60 * 24)
  return diff <= 7
}

function purchaseStatusText(s) {
  const map = { active: '进行中', completed: '已完成', expired: '已过期' }
  return map[s] || s
}

function purchaseStatusType(s) {
  const map = { active: 'primary', completed: 'success', expired: 'info' }
  return map[s] || 'info'
}

async function load() {
  if (activeTab.value === 'packages') {
    packages.value = await listPackages({ is_active: filterActive.value || undefined })
  } else {
    purchases.value = await listPurchases({ status: purchaseFilterStatus.value || undefined })
  }
  students.value = await listStudents()
}

function openPackageDialog(row = null) {
  packageForm.value = row ? { ...row } : { base_lessons: 10, bonus_lessons: 2, valid_days: 90 }
  packageDialogVisible.value = true
}

async function submitPackage() {
  if (packageForm.value.id) {
    await updatePackage(packageForm.value.id, packageForm.value)
  } else {
    await createPackage(packageForm.value)
  }
  packageDialogVisible.value = false
  await load()
}

async function togglePackage(row) {
  const text = row.is_active ? '禁用' : '启用'
  await ElMessageBox.confirm(`确认${text}该课程包？`, '提示', { type: 'warning' })
  await updatePackage(row.id, { ...row, is_active: !row.is_active })
  await load()
}

function openPurchaseDialog() {
  purchaseForm.value = { amount: 0 }
  purchaseDialogVisible.value = true
}

async function submitPurchase() {
  await purchasePackage(purchaseForm.value)
  purchaseDialogVisible.value = false
  await load()
}

async function consume(id) {
  await ElMessageBox.confirm('确认扣除一节课时？', '提示', { type: 'warning' })
  const res = await consumePackage(id)
  ElMessage.success(res.message + (res.alert ? '（剩余课时不足，请提醒续费）' : ''))
  await load()
}

onMounted(load)
</script>

<style scoped>
.toolbar { margin-bottom: 12px; }
.text-warning { color: #f59e0b; font-weight: bold; }
</style>
