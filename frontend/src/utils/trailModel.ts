// frontend/src/utils/trailModel.ts
/**
 * 把 STP 赋值字典解析为结构化的 trail 视图模型。
 *
 * 状态序列：branchValues[b][0] = 初始（input{b}_r1），
 * branchValues[b][r] = 第 r 轮输出（output{b}_r{r}）。N 轮 → N+1 个状态列。
 */

export interface Trail {
  index: number              // 1-based 序号
  weight: number             // total_weight
  branchValues: string[][]   // [branchIdx][stateIdx]
  perRoundWeight: number[]   // 每轮权重之和
}

const BOUNDARY_RE = /^(input|output)(\d+)_r(\d+)$/
/** 每轮权重变量：w_val_*（差分）/ weight_*（线性）；排除 total_weight */
const WEIGHT_RE = /^(?:w_val_|weight_).*_r(\d+)$/

function toInt(v: string | undefined): number {
  if (!v) return 0
  return parseInt(v, 16)
}

export function buildTrails(solutions: Array<Record<string, string>>): Trail[] {
  return solutions.map((sol, i) => {
    // 1. 收集每个分支的状态序列
    const inputs: Record<number, string> = {}
    const outputs: Record<number, Record<number, string>> = {}
    let maxRound = 0
    let maxBranch = 0

    for (const [key, value] of Object.entries(sol)) {
      const m = key.match(BOUNDARY_RE)
      if (!m) continue
      // 解构默认值兜住 noUncheckedIndexedAccess：匹配成功时二者必然有值
      const [, type, bStr = '0', rStr = '0'] = m
      const b = parseInt(bStr)
      const r = parseInt(rStr)
      if (b > maxBranch) maxBranch = b
      if (r > maxRound) maxRound = r
      if (type === 'input') {
        // 只认 r === 1：CVC 里还有轮间连接变量 input{b}_r2..rN（值等于前一轮输出），
        // 若无条件赋值，会被它们按 dict 顺序覆盖 → 初始状态显示成中间某一轮的值。
        if (r === 1) inputs[b] = value
      } else {
        ;(outputs[b] ||= {})[r] = value
      }
    }

    const branchValues: string[][] = []
    for (let b = 1; b <= maxBranch; b++) {
      const seq: string[] = [inputs[b] ?? 'N/A']
      for (let r = 1; r <= maxRound; r++) seq.push(outputs[b]?.[r] ?? 'N/A')
      branchValues.push(seq)
    }

    // 2. 每轮权重求和
    const perRoundWeight = new Array(maxRound).fill(0)
    for (const [key, value] of Object.entries(sol)) {
      const m = key.match(WEIGHT_RE)
      if (!m) continue
      const r = parseInt(m[1] ?? '0')
      if (r >= 1 && r <= maxRound) perRoundWeight[r - 1] += toInt(value)
    }

    return { index: i + 1, weight: toInt(sol.total_weight), branchValues, perRoundWeight }
  })
}

/** 展开阈值 = 最小权重 + 1（取整个结果集，不随分页变化） */
export function expandThreshold(trails: Trail[]): number {
  if (trails.length === 0) return 0
  return Math.min(...trails.map(t => t.weight)) + 1
}

export function isExpanded(trail: Trail, threshold: number): boolean {
  return trail.weight <= threshold
}

/**
 * 两条 trail 之间"值不同"的单元格，返回 [stateIdx, branchIdx][]。
 * 对齐到较短的一条（列数与分支数各取 min）。
 */
export function diffCells(a: Trail, b: Trail): Array<[number, number]> {
  const cols = Math.min(a.branchValues[0]?.length ?? 0, b.branchValues[0]?.length ?? 0)
  const branchCount = Math.min(a.branchValues.length, b.branchValues.length)
  const out: Array<[number, number]> = []
  for (let c = 0; c < cols; c++) {
    for (let br = 0; br < branchCount; br++) {
      const av = a.branchValues[br]?.[c]
      const bv = b.branchValues[br]?.[c]
      if (av !== bv) out.push([c, br])
    }
  }
  return out
}
