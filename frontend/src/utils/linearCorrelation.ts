// 线性 trail 的带符号相关度（与 backend/app/services/linear_correlation.py 同口径）。
//
// 一条 trail 的相关度 = 所有模加掩码三元组相关度之积：
//   c_trail = Π modadd_corr(a, b, c)
// STP 解里以 coeff_in1/in2/out_<node>_r{r} 的形式保存这些三元组。
// 线性 hull 的聚合必须是 Σ c_trail（会相消）；Σ|c_trail| 只是上界。

const COEFF_RE = /^coeff_(in1|in2|out)_(.+)_r(\d+)$/

/**
 * 从解里的边界变量推断字宽（hex 位数 × 4）。
 * 后端按 `width // 4` 位零填充边界值，所以 '0x2800' → 16 bit、'0x00002800' → 32 bit。
 * 推不出来时才回退 16（Speck-32 的历史默认）。
 */
export function inferWordWidth(solution: Record<string, string>): number {
  const boundary = /^(?:input|output)\d+_r\d+$/
  let maxHex = 0
  for (const [key, val] of Object.entries(solution ?? {})) {
    if (!boundary.test(key)) continue
    const hex = String(val).replace(/^0x/i, '')
    if (hex && /^[0-9a-f]+$/i.test(hex)) maxHex = Math.max(maxHex, hex.length)
  }
  return maxHex ? maxHex * 4 : 16
}

/** 模加线性相关 a·x ⊕ b·y ⊕ c·(x⊞y) 的精确带符号值（进位链 DP）。 */
export function modaddCorr(a: number, b: number, c: number, width = 16): number {
  let dp = [1, 0] // dp[carry]
  for (let i = 0; i < width; i++) {
    const ai = (a >>> i) & 1
    const bi = (b >>> i) & 1
    const ci = (c >>> i) & 1
    const next = [0, 0]
    for (let carry = 0; carry < 2; carry++) {
      const s = dp[carry]!
      if (s === 0) continue
      for (let xi = 0; xi < 2; xi++) {
        for (let yi = 0; yi < 2; yi++) {
          const zi = xi ^ yi ^ carry
          const carryOut = (xi & yi) | (xi & carry) | (yi & carry)
          const sign = ((ai * xi + bi * yi + ci * zi) & 1) ? -1 : 1
          next[carryOut]! += s * sign
        }
      }
    }
    dp = next
  }
  return (dp[0]! + dp[1]!) / 2 ** (2 * width)
}

/** 一条线性 trail 的带符号相关度；解里没有完整 modadd 三元组时返回 null。 */
export function trailSignedCorrelation(
  solution: Record<string, string>,
  width = inferWordWidth(solution),
): number | null {
  const groups = new Map<string, { in1?: number; in2?: number; out?: number }>()
  for (const [key, val] of Object.entries(solution ?? {})) {
    const m = key.match(COEFF_RE)
    if (!m) continue
    const [, role, tag, rnd] = m
    const v = parseInt(val, 16)
    if (!Number.isFinite(v)) continue
    const k = `${tag}|${rnd}`
    const g = groups.get(k) ?? {}
    if (role === 'in1') g.in1 = v
    else if (role === 'in2') g.in2 = v
    else g.out = v
    groups.set(k, g)
  }
  let corr = 1
  let found = false
  for (const g of groups.values()) {
    if (g.in1 === undefined || g.in2 === undefined || g.out === undefined) continue
    corr *= modaddCorr(g.in1, g.in2, g.out, width)
    found = true
  }
  return found ? corr : null
}
