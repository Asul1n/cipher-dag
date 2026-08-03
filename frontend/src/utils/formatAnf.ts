/**
 * 将 SymPy/原始字符串转换为 LaTeX 格式
 * 示例: "X1*X2 + X1" -> "X_{1}X_{2} \oplus X_{1}"
 */
export function formatAnfToLatex(rawAnf: string): string {
  if (!rawAnf || rawAnf === '0') return '0';
  if (rawAnf === '1') return '1';

  let formatted = rawAnf
    // 1. 移除 SymPy 的 Mod(..., 2) 外壳
    .replace(/^Mod\((.*),\s*2\)$/, '$1')
    // 2. 将加号 + 替换为 LaTeX 的异或符号 \oplus
    .replace(/\+/g, ' \\oplus ')
    // 3. 将乘号 * 替换为紧凑格式（去掉 *）
    .replace(/\*/g, '')
    // 4. 将 X1, X2 转换为下标格式 X_{1}, X_{2}
    .replace(/X(\d+)/g, 'X_{$1}')
    // 5. 将 K1, K2 等密钥变量也转换下标
    .replace(/K(\d+)/g, 'K_{$1}');

  return formatted;
}