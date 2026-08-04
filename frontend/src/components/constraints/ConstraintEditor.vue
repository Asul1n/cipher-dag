<!-- frontend/src/components/constraints/ConstraintEditor.vue -->

<template>
  <div class="constraint-editor">
    <el-form :model="form" :rules="rules" ref="formRef" label-width="100px">
      <el-form-item label="目标类型" prop="targetType">
        <el-select v-model="form.targetType" placeholder="选择目标类型" @change="onTargetTypeChange">
          <el-option label="输入变量" value="input" />
          <el-option label="输出变量" value="output" />
          <el-option label="中间节点" value="intermediate" />
        </el-select>
      </el-form-item>

      <el-form-item label="目标节点" prop="targetId">
        <el-select v-model="form.targetId" placeholder="选择目标节点" filterable>
          <el-option
            v-for="node in availableNodes"
            :key="node.id"
            :label="node.name || node.id"
            :value="node.id"
          />
        </el-select>
      </el-form-item>

      <el-form-item label="轮次" prop="round">
        <el-input-number v-model="form.round" :min="1" :max="maxRounds" />
      </el-form-item>

      <el-form-item label="值格式" prop="format">
        <el-select v-model="form.format" placeholder="选择值格式">
          <el-option label="十六进制" value="hex" />
          <el-option label="二进制" value="bin" />
          <el-option label="十进制" value="dec" />
        </el-select>
      </el-form-item>

      <el-form-item label="约束值" prop="value">
        <el-input
          v-model="form.value"
          :placeholder="valuePlaceholder"
          @input="onValueInput"
        >
          <template #append>
            <el-button @click="showFormatHelp">格式帮助</el-button>
          </template>
        </el-input>
        <div v-if="parseError" class="error-message">{{ parseError }}</div>
        <div v-if="parsedBits" class="parsed-preview">
          <span class="label">解析结果：</span>
          <span class="bits">{{ parsedBits }}</span>
        </div>
      </el-form-item>

      <el-form-item label="描述">
        <el-input
          v-model="form.description"
          type="textarea"
          :rows="2"
          placeholder="约束描述（可选）"
        />
      </el-form-item>

      <el-form-item label="启用">
        <el-switch v-model="form.enabled" />
      </el-form-item>

      <el-form-item>
        <el-button type="primary" @click="onSubmit">保存</el-button>
        <el-button @click="onCancel">取消</el-button>
      </el-form-item>
    </el-form>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import type { Constraint, ConstraintTargetType, ConstraintValueFormat } from '@/types/constraint'
import { parseConstraintValue, validateConstraintValue } from '@/utils/constraintParser'
import { useNodeStore } from '@/stores/useNodeStore'
import { useAnalysisStore } from '@/stores/useAnalysisStore'

interface Props {
  constraint?: Constraint
  mode: 'create' | 'edit'
}

interface Emits {
  (e: 'save', constraint: Omit<Constraint, 'id' | 'createdAt' | 'updatedAt'>): void
  (e: 'cancel'): void
}

const props = defineProps<Props>()
const emit = defineEmits<Emits>()

const nodeStore = useNodeStore()
const analysisStore = useAnalysisStore()

const formRef = ref<FormInstance>()
const parseError = ref<string>('')
const parsedBits = ref<string>('')

const form = ref({
  targetType: 'input' as ConstraintTargetType,
  targetId: '',
  round: 1,
  format: 'hex' as ConstraintValueFormat,
  value: '',
  description: '',
  enabled: true
})

// 计算属性：可用的节点列表
const availableNodes = computed(() => {
  const nodes = nodeStore.nodes
  const result: Array<{ id: string; name: string; type: string; bitwidth?: number }> = []

  if (form.value.targetType === 'input') {
    // 过滤输入节点
    nodes.forEach((node) => {
      if (node.type === 'plain-var' && node.data?.mode === 'input') {
        result.push({
          id: node.id,
          name: node.data?.name || node.id,
          type: node.type,
          bitwidth: node.data?.bitwidth
        })
      }
    })
  } else if (form.value.targetType === 'output') {
    // 过滤输出节点
    nodes.forEach((node) => {
      if (node.type === 'plain-var' && node.data?.mode === 'output') {
        result.push({
          id: node.id,
          name: node.data?.name || node.id,
          type: node.type,
          bitwidth: node.data?.bitwidth
        })
      }
    })
  } else {
    // 中间节点：所有非 plain-var 和 key-var 节点
    nodes.forEach((node) => {
      if (node.type !== 'plain-var' && node.type !== 'key-var') {
        result.push({
          id: node.id,
          name: node.data?.name || node.id,
          type: node.type,
          bitwidth: node.data?.bitwidth
        })
      }
    })
  }

  return result
})

// 计算属性：最大轮次
const maxRounds = computed(() => {
  // 从分析配置中获取轮次信息，默认为 10
  return (analysisStore as any).roundNum || 10
})

// 计算属性：值占位符
const valuePlaceholder = computed(() => {
  switch (form.value.format) {
    case 'hex':
      return '例如: 0x80, 0xAB?0'
    case 'bin':
      return '例如: 0b10000000, 0b10?0'
    case 'dec':
      return '例如: 128, 255'
    default:
      return ''
  }
})

// 获取目标节点的比特宽度
const getNodeWidth = computed(() => {
  const node = availableNodes.value.find(n => n.id === form.value.targetId)
  return node?.bitwidth || 32
})

// 表单验证规则
const rules: FormRules = {
  targetType: [
    { required: true, message: '请选择目标类型', trigger: 'change' }
  ],
  targetId: [
    { required: true, message: '请选择目标节点', trigger: 'change' }
  ],
  round: [
    { required: true, message: '请输入轮次', trigger: 'blur' }
  ],
  format: [
    { required: true, message: '请选择值格式', trigger: 'change' }
  ],
  value: [
    { required: true, message: '请输入约束值', trigger: 'blur' },
    { validator: validateValue, trigger: 'blur' }
  ]
}

// 自定义验证器：验证约束值
function validateValue(_rule: any, value: string, callback: any) {
  if (!value) {
    callback(new Error('请输入约束值'))
    return
  }

  const result = validateConstraintValue(value, form.value.format, getNodeWidth.value)
  if (!result.valid) {
    callback(new Error(result.error))
  } else {
    callback()
  }
}

// 事件处理：目标类型改变
function onTargetTypeChange() {
  form.value.targetId = ''
}

// 事件处理：值输入
function onValueInput() {
  if (!form.value.value) {
    parseError.value = ''
    parsedBits.value = ''
    return
  }

  try {
    const bits = parseConstraintValue(form.value.value, form.value.format, getNodeWidth.value)
    parseError.value = ''

    // 显示解析结果
    const bitStr = bits.map(b => b.value === 'free' ? '?' : b.value).join('')
    parsedBits.value = `Bits: ${bitStr}`
  } catch (error) {
    parseError.value = error instanceof Error ? error.message : '解析失败'
    parsedBits.value = ''
  }
}

// 事件处理：显示格式帮助
function showFormatHelp() {
  ElMessage.info({
    message: '支持格式：\n十六进制：0x80, 0xAB?0\n二进制：0b10000000, 0b10?0\n十进制：128\n通配符 ? 表示任意值',
    duration: 5000
  })
}

// 事件处理：提交表单
async function onSubmit() {
  if (!formRef.value) return

  await formRef.value.validate(async (valid) => {
    if (!valid) return

    try {
      // 解析约束值
      const bits = parseConstraintValue(form.value.value, form.value.format, getNodeWidth.value)

      // 构建约束对象
      const constraint: Omit<Constraint, 'id' | 'createdAt' | 'updatedAt'> = {
        targetType: form.value.targetType,
        targetId: form.value.targetId,
        targetName: availableNodes.value.find(n => n.id === form.value.targetId)?.name,
        round: form.value.round,
        value: form.value.value,
        format: form.value.format,
        width: getNodeWidth.value,
        bits,
        description: form.value.description,
        enabled: form.value.enabled
      }

      emit('save', constraint)
    } catch (error) {
      ElMessage.error(error instanceof Error ? error.message : '保存失败')
    }
  })
}

// 事件处理：取消
function onCancel() {
  emit('cancel')
}

// 初始化：编辑模式
if (props.mode === 'edit' && props.constraint) {
  Object.assign(form.value, {
    targetType: props.constraint.targetType,
    targetId: props.constraint.targetId,
    round: props.constraint.round,
    format: props.constraint.format,
    value: props.constraint.value,
    description: props.constraint.description || '',
    enabled: props.constraint.enabled
  })
}
</script>

<style scoped>
.constraint-editor {
  padding: 20px;
}

.error-message {
  color: #f56c6c;
  font-size: 12px;
  margin-top: 5px;
}

.parsed-preview {
  margin-top: 5px;
  font-size: 12px;
}

.parsed-preview .label {
  color: #606266;
}

.parsed-preview .bits {
  color: #409eff;
  font-family: monospace;
}
</style>