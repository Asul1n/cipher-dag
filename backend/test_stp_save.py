#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试 STP 结果保存和提取功能
"""

import sys
from pathlib import Path

# 添加项目路径（运行目录应该是 backend/app）
script_dir = Path(__file__).parent / "app"
sys.path.insert(0, str(script_dir))

from services.solvers.stp_solver import STPSolver
from services.exporters.extractor import parse_stp_counterexample, extract_total_weight, log_differential_trail
from schemas.analysis_schema import SearchConfig, SearchMode

def test_save_and_extract():
    """测试结果保存和提取功能"""

    # 模拟 STP 输出结果
    # 注意：STP counterexample 使用 := 而不是 =
    mock_stp_output = """
ASSERT( input1_r1 := 0hex20800000 );
ASSERT( input2_r1 := 0hex4ADFE0FF );
ASSERT( output1_r1 := 0hex804007F4 );
ASSERT( output2_r1 := 0hexFF80008C );
ASSERT( total_weight := 0hex0080 );
Invalid.
"""

    # 创建求解器实例
    solver = STPSolver(save_results=True)

    # 模拟一个简单的 CVC 约束（用于保存）
    cvc_code = """
% Test CVC for Ballet cipher
input1_r1 : BITVECTOR(32);
input2_r1 : BITVECTOR(32);
output1_r1 : BITVECTOR(32);
output2_r1 : BITVECTOR(32);
total_weight : BITVECTOR(16);

QUERY(FALSE);
COUNTEREXAMPLE;
"""

    # 创建搜索配置
    config = SearchConfig(mode=SearchMode.SINGLE, params={})

    # 手动提取 mock 数据中的变量
    import re
    res_pattern = re.compile(
        r"ASSERT\(\s*([A-Za-z0-9_]+)\s*:=\s*(0(?:bin|hex|x)?[0-9A-Fa-f]+)\s*\);"
    )
    results = [{var: val for var, val in res_pattern.findall(mock_stp_output)}]

    print(f"\n模拟求解完成，找到 {len(results)} 条路径")

    # 调用保存和分析方法
    solver._save_and_analyze_results(
        results=results,
        cvc_code=cvc_code,
        algorithm_name="TestCipher",
        branch_num=4,
        round_num=1,
        mode="single"
    )

    print(f"结果已保存到: {solver.results_dir}")

    # 测试 extractor 功能
    if results:
        solution = results[0]
        stp_output = solver._format_solution_as_stp_output(solution)

        print("\n" + "="*60)
        print("测试 extractor 功能:")
        print("="*60)

        # 提取差分路径
        diffs = parse_stp_counterexample(stp_output, branch_num=4)
        print(f"\n提取的差分路径结构: {list(diffs.keys())}")

        # 提取权重
        weight = extract_total_weight(stp_output)
        print(f"提取的总权重: {weight}")

        print("\n完整差分路径日志:")
        log_differential_trail(stp_output, algorithm_name="TestCipher", branch_num=4, round_num=1)

if __name__ == "__main__":
    test_save_and_extract()