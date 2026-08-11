<template>
  <el-dialog
    :model-value="visible"
    :title="mode === 'save' ? '保存到轮函数库' : '编辑轮函数条目'"
    width="480px"
    :close-on-click-modal="false"
    append-to-body
    @update:model-value="(v: boolean) => emit('update:visible', v)"
  >
    <el-form label-position="top" size="small">
      <el-form-item label="名称（必填）">
        <el-input v-model="form.name" placeholder="例如：我的 SPECK 变体" />
      </el-form-item>
      <el-form-item label="分支数">
        <el-input-number v-model="form.branchNum" :min="1" :max="16" />
      </el-form-item>
      <el-form-item label="比特数">
        <el-input-number v-model="form.bitwidth" :min="1" :max="256" />
      </el-form-item>
      <el-form-item label="标签">
        <div class="tag-editor">
          <el-tag
            v-for="(tag, i) in form.tags"
            :key="`${tag}-${i}`"
            closable
            size="small"
            @close="form.tags.splice(i, 1)"
          >{{ tag }}</el-tag>
          <el-input
            v-if="tagInputVisible"
            ref="tagInputRef"
            v-model="newTag"
            size="small"
            style="width: 120px"
            @keyup.enter="confirmTag"
            @blur="confirmTag"
          />
          <el-button v-else size="small" @click="showTagInput">+ 标签</el-button>
        </div>
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button size="small" @click="emit('update:visible', false)">取消</el-button>
      <el-button type="primary" size="small" :disabled="!form.name.trim()" @click="handleConfirm">
        {{ mode === 'save' ? '保存' : '保存修改' }}
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, reactive, watch, nextTick } from 'vue'

export interface RoundFunctionForm {
  name: string
  branchNum: number
  bitwidth: number
  tags: string[]
}

const props = defineProps<{
  visible: boolean
  mode: 'save' | 'edit'
  initial: RoundFunctionForm
}>()

const emit = defineEmits<{
  'update:visible': [v: boolean]
  confirm: [form: RoundFunctionForm]
}>()

const form = reactive<RoundFunctionForm>({
  name: '', branchNum: 1, bitwidth: 8, tags: [],
})

watch(
  () => props.visible,
  (v) => {
    if (v) {
      form.name = props.initial.name
      form.branchNum = props.initial.branchNum
      form.bitwidth = props.initial.bitwidth
      form.tags = [...props.initial.tags]
    }
  }
)

const newTag = ref('')
const tagInputVisible = ref(false)
const tagInputRef = ref<any>(null)

function showTagInput() {
  tagInputVisible.value = true
  nextTick(() => tagInputRef.value?.focus?.())
}

function confirmTag() {
  const tag = newTag.value.trim()
  if (tag && !form.tags.includes(tag)) form.tags.push(tag)
  newTag.value = ''
  tagInputVisible.value = false
}

function handleConfirm() {
  emit('confirm', { ...form })
}
</script>

<style scoped>
.tag-editor {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
}
</style>
