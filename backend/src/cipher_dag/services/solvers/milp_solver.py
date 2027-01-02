# -*- coding: utf-8 -*-
"""
MILP 求解器后端

使用 CBC 求解器求解 MILP 模型。
"""

import pulp
from typing import List, Dict, Optional, Any
from loguru import logger
from cipher_dag.schemas.analysis_schema import SolveStatus
from .base_solver import BaseSolver
from cipher_dag.services.constraint_builders.base import ConstraintResult


class MilpSolver(BaseSolver):
    """
    MILP 求解器后端

    支持 CBC 求解器，可扩展支持其他求解器（Gurobi, CPLEX 等）。
    """

    def __init__(self, solver_name: str = "CBC", timeout: int = 300):
        """
        初始化 MILP 求解器

        Args:
            solver_name: 求解器名称（"CBC", "Gurobi", "CPLEX" 等）
            timeout: 求解超时时间（秒）
        """
        self.solver_name = solver_name.lower()
        self.timeout = timeout

        self._status: SolveStatus = SolveStatus.UNKNOWN
        self._objective_value: Optional[float] = None
        self._solution: Dict[str, float] = {}
        self._statistics: Dict[str, Any] = {}

    def solve(self, constraints: ConstraintResult, config: Dict) -> List[Dict[str, str]]:
        """
        执行 MILP 求解

        Args:
            constraints: 约束构建结果（包含 PuLP 问题实例）
            config: 求解配置

        Returns:
            List[Dict[str, str]]: 变量赋值列表
        """
        problem = constraints.metadata.get('problem')
        if not problem:
            logger.error("未找到 MILP 问题实例")
            self._status = SolveStatus.ERROR
            return []

        # 获取求解参数
        timeout = config.get('timeout', self.timeout)
        gap = config.get('gap', 0.01)

        # 创建求解器
        solver = self._get_solver(timeout, gap)

        # 执行求解
        logger.info(f"开始 MILP 求解，超时={timeout}s，gap={gap}")
        status = problem.solve(solver)

        # 解析状态
        self._status = self._parse_status(status)

        if self._status != SolveStatus.SAT:
            logger.info(f"MILP 求解状态: {self._status}")
            return []

        # 提取解
        self._objective_value = pulp.value(problem.objective)
        self._solution = {v.name: v.varValue for v in problem.variables() if v.varValue is not None}

        # 提取统计信息
        self._statistics = self._extract_statistics(solver, problem)

        logger.info(f"MILP 求解成功，目标值={self._objective_value}, 变量数={len(self._solution)}")

        # 根据模式返回结果
        mode = config.get('mode', 'single')
        if mode == 'single' or mode == 'optimal':
            return [self._format_solution(self._solution)]
        elif mode == 'all_sat':
            return self._enumerate_solutions(problem, solver, config)

        return [self._format_solution(self._solution)]

    def get_status(self) -> SolveStatus:
        """获取最近一次求解状态"""
        return self._status

    def get_objective_value(self) -> Optional[float]:
        """获取目标函数值"""
        return self._objective_value

    def get_statistics(self) -> Dict[str, Any]:
        """获取求解统计信息"""
        return self._statistics

    def export_to_file(self, constraints: ConstraintResult, filepath: str) -> None:
        """
        导出为 LP/MPS 文件

        Args:
            constraints: 约束构建结果
            filepath: 文件路径
        """
        problem = constraints.metadata.get('problem')
        if not problem:
            logger.error("未找到 MILP 问题实例")
            return

        if filepath.endswith('.lp'):
            problem.writeLP(filepath)
            logger.info(f"已导出 LP 文件: {filepath}")
        elif filepath.endswith('.mps'):
            problem.writeMPS(filepath)
            logger.info(f"已导出 MPS 文件: {filepath}")
        else:
            logger.warning(f"不支持的文件格式: {filepath}")

    # ------------------------------------------------------------------ #
    #  内部方法
    # ------------------------------------------------------------------ #

    def _get_solver(self, timeout: int, gap: float):
        """
        获取求解器实例

        Args:
            timeout: 超时时间（秒）
            gap: 最优解间隔

        Returns:
            求解器实例
        """
        if self.solver_name == "cbc":
            return pulp.PULP_CBC_CMD(
                timeLimit=timeout,
                fracGap=gap,
                msg=True
            )
        elif self.solver_name == "gurobi":
            return pulp.GUROBI_CMD(
                timeLimit=timeout,
                gap=gap
            )
        elif self.solver_name == "glpk":
            return pulp.GLPK_CMD(
                timeLimit=timeout
            )
        else:
            logger.warning(f"未知求解器 {self.solver_name}，使用 CBC")
            return pulp.PULP_CBC_CMD(
                timeLimit=timeout,
                fracGap=gap,
                msg=True
            )

    def _parse_status(self, pulp_status: int) -> SolveStatus:
        """
        将 PuLP 状态映射为系统状态

        Args:
            pulp_status: PuLP 求解状态码

        Returns:
            SolveStatus: 系统求解状态
        """
        status_map = {
            pulp.LpStatusOptimal: SolveStatus.SAT,
            pulp.LpStatusNotSolved: SolveStatus.TIMEOUT,
            pulp.LpStatusInfeasible: SolveStatus.UNSAT,
            pulp.LpStatusUnbounded: SolveStatus.ERROR,
        }
        return status_map.get(pulp_status, SolveStatus.UNKNOWN)

    def _format_solution(self, solution: Dict[str, float]) -> Dict[str, str]:
        """
        将 MILP 解格式化为统一格式

        将分离的比特变量 (x_0, x_1, ..., x_31) 合并为比特向量。

        Args:
            solution: 变量名到值的映射

        Returns:
            Dict[str, str]: 格式化后的解
        """
        # 按变量前缀分组
        grouped: Dict[str, List[tuple]] = {}
        for name, value in solution.items():
            # 检查是否是比特变量（格式：varname_bitidx）
            if '_' in name:
                # 尝试解析比特索引
                parts = name.rsplit('_', 1)
                if len(parts) == 2:
                    base, idx_str = parts
                    try:
                        idx = int(idx_str)
                        if base not in grouped:
                            grouped[base] = []
                        grouped[base].append((idx, value))
                    except ValueError:
                        # 不是比特变量，保留原样
                        pass

        # 合并为比特向量
        result = {}
        for base, bits in grouped.items():
            bits_sorted = sorted(bits, key=lambda x: x[0])
            bitstring = ''.join(
                '1' if int(round(v)) == 1 else '0'
                for _, v in bits_sorted
            )
            result[base] = f"0bin{bitstring}"

        # 保留非比特变量
        for name, value in solution.items():
            if name not in grouped and '_' not in name:
                # 整数或连续变量
                result[name] = str(int(round(value)))

        return result

    def _enumerate_solutions(self, problem, solver, config: Dict) -> List[Dict]:
        """
        枚举多个解（ALL_SAT 模式）

        通过添加切割约束来枚举不同的解。

        Args:
            problem: PuLP 问题实例
            solver: 求解器
            config: 配置

        Returns:
            List[Dict]: 解列表
        """
        limit = config.get('limit', 10)
        solutions = []

        for i in range(limit):
            if i > 0:
                # 添加切割约束：排除前一个解
                self._add_cutting_plane(problem)

            status = problem.solve(solver)

            if status != pulp.LpStatusOptimal:
                logger.info(f"ALL_SAT 结束于第 {i} 次: {self._parse_status(status)}")
                break

            sol = {v.name: v.varValue for v in problem.variables() if v.varValue is not None}
            solutions.append(self._format_solution(sol))

            logger.info(f"找到第 {i+1} 个解")

        return solutions

    def _add_cutting_plane(self, problem) -> None:
        """
        添加切割约束，排除当前解

        确保下一个解与当前解不同。
        """
        # 找到所有输入比特变量，构建"至少有一个比特不同"的约束
        input_bits = [
            v for v in problem.variables()
            if v.name.startswith('input') and v.varValue is not None
        ]

        if input_bits:
            # 至少有一个输入比特改变
            problem += (
                pulp.lpSum([
                    v if v.varValue < 0.5 else (1 - v)
                    for v in input_bits
                ]) >= 1,
                f"cutting_plane_{len(problem.constraints)}"
            )

    def _extract_statistics(self, solver, problem) -> Dict[str, Any]:
        """
        提取求解统计信息

        Args:
            solver: 求解器实例
            problem: 问题实例

        Returns:
            Dict[str, Any]: 统计信息
        """
        stats = {
            'objective_value': self._objective_value,
            'variable_count': len(self._solution),
            'constraint_count': len(problem.constraints),
        }

        # 尝试提取求解时间（取决于求解器）
        try:
            # CBC 的求解时间通常在日志中，这里用近似方法
            stats['solve_time'] = None
        except Exception:
            pass

        return stats