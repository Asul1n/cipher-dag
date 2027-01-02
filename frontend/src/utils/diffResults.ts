// frontend/src/utils/diffResults.ts

/**
 * 从 solution 中提取变量
 */
export function extractVariables(solution: Record<string, string>) {
  const rounds: Record<number, {
    branches: Record<number, { input: string; output: string }>
  }> = {}

  // 遍历所有变量
  for (const [key, value] of Object.entries(solution)) {
    // 匹配 input{branch}_r{round} 或 output{branch}_r{round}
    const match = key.match(/^(input|output)(\d+)_r(\d+)$/)
    if (!match) continue

    const [, type, branchStr, roundStr] = match
    if (!branchStr || !roundStr) continue
    const branch = parseInt(branchStr, 10)
    const round = parseInt(roundStr, 10)

    if (!rounds[round]) {
      rounds[round] = { branches: {} }
    }
    if (!rounds[round].branches[branch]) {
      rounds[round].branches[branch] = { input: '', output: '' }
    }

    if (type === 'input') {
      rounds[round].branches[branch].input = value
    } else {
      rounds[round].branches[branch].output = value
    }
  }

  return rounds
}

/**
 * 扁平化 solutions 为表格行
 */
export interface TableRow {
  index: string
  solutionId: number
  round: number
  branch: number
  input: string
  output: string
  weight: string
  pathIndex: number
}

export function flattenSolutions(
  solutions: Array<Record<string, string>>
): TableRow[] {
  return solutions.flatMap((sol, solIndex) => {
    const rounds = extractVariables(sol)
    const weight = sol.total_weight || '0x0000'

    const rows: TableRow[] = []

    for (const [roundNum, roundData] of Object.entries(rounds)) {
      for (const [branchNum, branchData] of Object.entries(roundData.branches)) {
        rows.push({
          index: `${solIndex + 1}-${roundNum}-${branchNum}`,
          solutionId: solIndex,
          round: parseInt(roundNum),
          branch: parseInt(branchNum),
          input: branchData.input || 'N/A',
          output: branchData.output || 'N/A',
          weight,
          pathIndex: solIndex + 1
        })
      }
    }

    return rows.sort((a, b) => {
      if (a.solutionId !== b.solutionId) return a.solutionId - b.solutionId
      if (a.round !== b.round) return a.round - b.round
      return a.branch - b.branch
    })
  })
}

/**
 * 格式化十六进制值
 */
export function formatHex(value: string): string {
  if (!value || value === 'N/A') return value

  // 统一为 0x 格式
  if (value.startsWith('0hex')) {
    return '0x' + value.slice(4)
  }
  if (value.startsWith('0bin')) {
    // 二进制转十六进制
    const binary = value.slice(4)
    const decimal = parseInt(binary, 2)
    return '0x' + decimal.toString(16).toUpperCase().padStart(8, '0')
  }

  return value.toUpperCase()
}