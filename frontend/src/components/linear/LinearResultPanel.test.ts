// frontend/src/components/linear/LinearResultPanel.test.ts
/**
 * 集成验收：用真实 Speck-32 4 轮**线性**数据挂载线性面板。
 *
 * 数据取自固定路径线性分析（掩码 0x0008,0x0008 → 0x5820,0x4020，枚举 60 条轨迹）：
 * 真实相关度是**带符号**和 Σc = +2^-23.80；旧口径按绝对值相加 Σ|c| = 2^-20.61，
 * 高估了 9.1 倍。面板必须展示带符号的和，并把 Σ|c| 明确标为「上界（旧口径）」。
 */
import { describe, it, expect, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'

vi.mock('echarts', () => ({
  init: () => ({ setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() }),
}))

import LinearResultPanel from './LinearResultPanel.vue'
import type { AnalysisResult } from '@/stores/useResultsStore'

/** 前 2 条真实轨迹（权重 0x1D / 0x1A），用于走通「面板 → TrailList」链路 */
const SOLUTIONS =   [
    {
      "input1_r3": "0x6A04",
      "v_xor_node_wh_YFFzp_r3": "0x0808",
      "weight_coeff_out_node_6W4RYIQN_r3": "0x000A",
      "v_rotate_node_IwztOFHI_r2": "0x88A1",
      "input1_r2": "0x7AA8",
      "coeff_out_node_6W4RYIQN_r1": "0x1880",
      "output2_r3": "0x0808",
      "total_weight": "0x001D",
      "output1_r2": "0x6A04",
      "output2_r1": "0x6228",
      "v_xor_node_SZIIcn_i_r1": "0x7AA8",
      "v_xor_node_wh_YFFzp_r2": "0x0AD0",
      "output2_r2": "0x0AD0",
      "coeff_in2_node_6W4RYIQN_r2": "0x609C",
      "coeff_out_node_6W4RYIQN_r2": "0x60D4",
      "input2_r3": "0x0AD0",
      "v_xor_node_SZIIcn_i_r2": "0x6A04",
      "coeff_in1_node_6W4RYIQN_r2": "0x50F5",
      "v_rotate_node_XpCXbwI7_r4": "0x1800",
      "v_modadd_node_6W4RYIQN_r1": "0x7AA8",
      "v_rotate_node_XpCXbwI7_r2": "0x50F5",
      "coeff_in1_node_6W4RYIQN_r1": "0x1000",
      "v_rotate_node_IwztOFHI_r4": "0x2020",
      "coeff_in2_node_6W4RYIQN_r1": "0x1882",
      "input2_r2": "0x6228",
      "input2_r4": "0x0808",
      "carry_coeff_out_node_6W4RYIQN_r4": "0b00001000000000000",
      "v_rotate_node_IwztOFHI_r3": "0x2B40",
      "carry_coeff_out_node_6W4RYIQN_r3": "0b00000111111111100",
      "output1_r3": "0x000C",
      "coeff_in1_node_6W4RYIQN_r3": "0x08D4",
      "carry_coeff_out_node_6W4RYIQN_r1": "0b00001111111111100",
      "coeff_in2_node_6W4RYIQN_r3": "0x08D2",
      "v_modadd_node_6W4RYIQN_r3": "0x000C",
      "v_xor_node_wh_YFFzp_r1": "0x6228",
      "output1_r1": "0x7AA8",
      "weight_coeff_out_node_6W4RYIQN_r4": "0x0001",
      "weight_coeff_out_node_6W4RYIQN_r2": "0x0007",
      "weight_coeff_out_node_6W4RYIQN_r1": "0x000B",
      "input1_r1": "0x0008",
      "input2_r1": "0x0008",
      "coeff_out_node_6W4RYIQN_r3": "0x0804",
      "v_xor_node_SZIIcn_i_r3": "0x000C",
      "v_rotate_node_XpCXbwI7_r1": "0x1000",
      "v_rotate_node_IwztOFHI_r1": "0x0020",
      "carry_coeff_out_node_6W4RYIQN_r2": "0b00110000011010110",
      "v_rotate_node_XpCXbwI7_r3": "0x08D4",
      "coeff_in2_node_6W4RYIQN_r4": "0x1800",
      "output2_r4": "0x4020",
      "coeff_in1_node_6W4RYIQN_r4": "0x1800",
      "input1_r4": "0x000C",
      "coeff_out_node_6W4RYIQN_r4": "0x1800",
      "v_modadd_node_6W4RYIQN_r2": "0x6A04",
      "v_modadd_node_6W4RYIQN_r4": "0x5820",
      "v_xor_node_SZIIcn_i_r4": "0x5820",
      "output1_r4": "0x5820",
      "v_xor_node_wh_YFFzp_r4": "0x4020"
    },
    {
      "total_weight": "0x001E",
      "input1_r3": "0x4204",
      "output2_r1": "0x4A30",
      "v_rotate_node_IwztOFHI_r4": "0x2020",
      "v_xor_node_SZIIcn_i_r1": "0x58B4",
      "output2_r3": "0x0808",
      "output2_r2": "0x0A04",
      "v_xor_node_SZIIcn_i_r2": "0x4204",
      "input2_r4": "0x0808",
      "carry_coeff_out_node_6W4RYIQN_r4": "0b00001000000000000",
      "v_rotate_node_IwztOFHI_r3": "0x2810",
      "coeff_in1_node_6W4RYIQN_r3": "0x0884",
      "coeff_out_node_6W4RYIQN_r2": "0x4800",
      "carry_coeff_out_node_6W4RYIQN_r1": "0b00001111111111111",
      "coeff_in1_node_6W4RYIQN_r2": "0x68B1",
      "v_xor_node_wh_YFFzp_r3": "0x0808",
      "input2_r3": "0x0A04",
      "carry_coeff_out_node_6W4RYIQN_r3": "0b00000111100000100",
      "input1_r4": "0x000C",
      "output2_r4": "0x4020",
      "coeff_out_node_6W4RYIQN_r3": "0x0804",
      "coeff_in2_node_6W4RYIQN_r1": "0x1284",
      "v_rotate_node_XpCXbwI7_r3": "0x0884",
      "v_rotate_node_XpCXbwI7_r4": "0x1800",
      "input1_r2": "0x58B4",
      "weight_coeff_out_node_6W4RYIQN_r3": "0x0005",
      "v_rotate_node_IwztOFHI_r2": "0x28C1",
      "v_rotate_node_XpCXbwI7_r2": "0x68B1",
      "coeff_in2_node_6W4RYIQN_r2": "0x48B1",
      "weight_coeff_out_node_6W4RYIQN_r1": "0x000C",
      "v_rotate_node_XpCXbwI7_r1": "0x1000",
      "coeff_in2_node_6W4RYIQN_r3": "0x0806",
      "output1_r3": "0x000C",
      "coeff_in2_node_6W4RYIQN_r4": "0x1800",
      "v_xor_node_wh_YFFzp_r2": "0x0A04",
      "output1_r2": "0x4204",
      "v_xor_node_SZIIcn_i_r3": "0x000C",
      "input2_r2": "0x4A30",
      "v_xor_node_wh_YFFzp_r1": "0x4A30",
      "output1_r1": "0x58B4",
      "v_modadd_node_6W4RYIQN_r1": "0x58B4",
      "weight_coeff_out_node_6W4RYIQN_r4": "0x0001",
      "weight_coeff_out_node_6W4RYIQN_r2": "0x000C",
      "input1_r1": "0x0008",
      "coeff_out_node_6W4RYIQN_r1": "0x1284",
      "input2_r1": "0x0008",
      "coeff_in1_node_6W4RYIQN_r1": "0x1000",
      "v_rotate_node_IwztOFHI_r1": "0x0020",
      "carry_coeff_out_node_6W4RYIQN_r2": "0b00100111111111111",
      "v_modadd_node_6W4RYIQN_r3": "0x000C",
      "v_modadd_node_6W4RYIQN_r2": "0x4204",
      "coeff_in1_node_6W4RYIQN_r4": "0x1800",
      "coeff_out_node_6W4RYIQN_r4": "0x1800",
      "v_modadd_node_6W4RYIQN_r4": "0x5820",
      "v_xor_node_SZIIcn_i_r4": "0x5820",
      "output1_r4": "0x5820",
      "v_xor_node_wh_YFFzp_r4": "0x4020"
    }
  ]

const RESULT = {
  task_id: 't-linear',
  status: 'success',
  domain: 'linear',
  task_type: 'fixed_path_linear',
  execution_time: 1.23,
  data: {
    solve_status: 'sat',
    engine: 'stp',
    algorithm: 'Speck-32',
    round_num: 4,
    solutions: SOLUTIONS,
    // —— 本次改动涉及的字段（后端实测值）——
    total_correlation: 6.8576113676e-08,
    correlation_power2: '+2^-23.80',
    abs_total_correlation: 6.24348800216e-07,
    abs_correlation_power2: '2^-20.61',
    trail_count: 60,
    returned: 60,
    truncated: false,
    output_fixed: true,
    strategy: 'enumerate',
    weights_sorted: false,
    input_masks: ['0x0008', '0x0008'],
    output_masks: ['0x5820', '0x4020'],
  },
} as unknown as AnalysisResult

function mountPanel(data: AnalysisResult | null = RESULT) {
  return mount(LinearResultPanel, {
    props: { data },
    global: { plugins: [createPinia(), ElementPlus] },
  })
}

describe('LinearResultPanel 相关度展示', () => {
  it('总相关显示带符号的和，而非绝对值口径', () => {
    const w = mountPanel()
    const summary = w.find('.fixed-path-summary')
    expect(summary.text()).toContain('总相关')
    expect(summary.text()).toContain('+2^-23.80')
    expect(summary.text()).toContain('60')
  })

  it('Σ|c| 作为「上界（旧口径）」单独列出，不冒充真实相关度', () => {
    const summary = mountPanel().find('.fixed-path-summary')
    expect(summary.text()).toContain('上界')
    expect(summary.text()).toContain('2^-20.61')
    expect(summary.text()).toContain('旧口径')
  })

  it('两者相差 9.1 倍时给出相消提示', () => {
    const alert = mountPanel().find('.cancellation-alert')
    expect(alert.exists()).toBe(true)
    expect(alert.text()).toContain('带符号')
    expect(alert.text()).toContain('9.1 倍')
  })

  it('旧结果（无 abs_* 字段）不显示上界，也不误报相消', () => {
    const legacy = {
      ...RESULT,
      data: { ...RESULT.data, abs_total_correlation: undefined, abs_correlation_power2: undefined },
    } as unknown as AnalysisResult
    const w = mountPanel(legacy)
    expect(w.find('.fixed-path-summary').text()).toContain('+2^-23.80')
    expect(w.find('.fixed-path-summary').text()).not.toContain('上界')
    expect(w.find('.cancellation-alert').exists()).toBe(false)
  })

  it('两口径一致（比值 ≈1）时不弹相消提示', () => {
    const same = {
      ...RESULT,
      data: {
        ...RESULT.data,
        total_correlation: 2 ** -20.61,
        abs_total_correlation: 2 ** -20.61,
      },
    } as unknown as AnalysisResult
    expect(mountPanel(same).find('.cancellation-alert').exists()).toBe(false)
  })

  it('只固定输出（input_fixed=false）时提示统计值只是已枚举轨迹之和', () => {
    const onlyOutput = {
      ...RESULT,
      data: { ...RESULT.data, input_fixed: false, output_fixed: true },
    } as unknown as AnalysisResult
    const w = mountPanel(onlyOutput)
    const alert = w.find('.output-free-alert')
    expect(alert.exists()).toBe(true)
    expect(alert.text()).toContain('输入')
  })

  it('两端都固定时不出现该提示（统计值是真实相关）', () => {
    const both = {
      ...RESULT,
      data: { ...RESULT.data, input_fixed: true, output_fixed: true },
    } as unknown as AnalysisResult
    expect(mountPanel(both).find('.output-free-alert').exists()).toBe(false)
  })
})
