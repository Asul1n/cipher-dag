# backend/app/api/linear_router.py
import json
import uuid
import time
import asyncio
from loguru import logger
from fastapi import APIRouter, HTTPException, Body
from cipher_dag.services.analyzers.stp_linear_analyzer import StpLinearAnalyzer
from cipher_dag.services.solvers.stp_solver import STPSolver, STPTimeoutError
from cipher_dag.services.exporters.extractor import parse_weight_value
from cipher_dag.services.solvers.search_registry import SearchContext, SearchRegistry
from cipher_dag.schemas.analysis_schema import (
    UniversalAnalysisResponse,
    TaskStatus,
    AnalysisDomain,
    AnalysisTaskType,
    SolveStatus,
    SearchConfig,
    SearchMode
)
from typing import Dict, Any

router = APIRouter()


def _build_linear_summary(solutions, branch_num: int, round_num: int) -> Dict[str, Any]:
    """
    从 STP 反例 solution 推导线性特征结构化摘要，供前端面板直接渲染。

    solution 是 {变量名: 值} 字典，变量命名 input{b}_r{r} / output{b}_r{r} / total_weight。
    返回：
      input_masks  : 第 1 轮输入掩码（按分支顺序）
      output_masks : 最后一轮输出掩码（按分支顺序）
      round_masks  : 每轮 {input{b}_r{r}: val, output{b}_r{r}: val} 数组
      total_bias   : 从 total_weight 推导的相关偏差 2^-w
    """
    if not solutions:
        return {}

    sol = solutions[0]
    input_masks: list = []
    output_masks: list = []
    round_masks: list = []

    for r in range(1, round_num + 1):
        round_dict: Dict[str, str] = {}
        for b in range(1, branch_num + 1):
            in_var = f"input{b}_r{r}"
            out_var = f"output{b}_r{r}"
            if in_var in sol:
                round_dict[in_var] = sol[in_var]
                if r == 1:
                    input_masks.append(sol[in_var])
            if out_var in sol:
                round_dict[out_var] = sol[out_var]
                if r == round_num:
                    output_masks.append(sol[out_var])
        if round_dict:
            round_masks.append(round_dict)

    total_bias = None
    total_weight = sol.get('total_weight')
    if total_weight:
        try:
            weight_int = parse_weight_value(total_weight)
            total_bias = f"2^-{weight_int}"
        except (ValueError, AttributeError):
            total_bias = None

    return {
        "input_masks": input_masks,
        "output_masks": output_masks,
        "round_masks": round_masks,
        "total_bias": total_bias,
    }


@router.post("/linear", response_model=UniversalAnalysisResponse)
async def analyze_linear(payload: dict = Body(...)):
    """
    线性密码分析端点

    支持：
    - 单路径验证
    - 最优线性特征搜索
    - 所有线性路径枚举
    - 用户约束系统
    """
    start_time = time.time()

    try:
        # 固定路径验证模式：分派到 fixed_path 处理器
        if payload.get('mode') == 'fixed':
            result_data = await asyncio.to_thread(
                SearchRegistry.call, 'fixed', SearchContext(mode='fixed', payload=payload))
            return UniversalAnalysisResponse(
                task_id=str(uuid.uuid4()),
                status=TaskStatus.SUCCESS,
                domain=AnalysisDomain.LINEAR,
                task_type=AnalysisTaskType.LINEAR_FIXED_PATH,
                execution_time=round(time.time() - start_time, 2),
                data=result_data,
            )

        basic_params = payload.get('basicParams', {})
        constraints = payload.get('constraints', [])
        mode_str = payload.get('mode', 'single')
        solver_config = payload.get('solverConfig', {})

        logger.info(
            f"线性分析请求: algo={basic_params.get('algorithmName', 'Unknown')}, "
            f"rounds={basic_params.get('roundNum', 1)}, "
            f"mode={mode_str}, "
            f"constraints={len(constraints)}"
        )

        # 1. 创建线性分析器
        analyzer = StpLinearAnalyzer(payload)

        # 2. 设置用户约束
        if constraints:
            analyzer.set_user_constraints(constraints)

        # 3. 生成 CVC 约束
        base_result = await asyncio.to_thread(analyzer.parse)

        if not base_result or not base_result.get("cvc"):
            raise RuntimeError("CVC 约束生成失败：无有效输出")

        cvc_code = base_result["cvc"]
        logger.info(f"CVC 生成完成: {len(cvc_code)} 字符")

        mode_str = payload.get('mode', 'single')
        canonical = SearchRegistry.canonical(mode_str)
        if not SearchRegistry.is_registered(canonical):
            logger.warning(f"未知搜索模式 '{mode_str}'，回退 single")
            canonical = 'single'
        mapped_mode = canonical

        # 5. 调用 STP 求解器
        algorithm_name = basic_params.get('algorithmName', 'Unknown')
        round_num = int(basic_params.get('roundNum', 1))
        branch_num = int(basic_params.get('branchNum', 4))

        params = solver_config if solver_config else {}
        solver_timeout = int(params.get('timeout', 120))
        solver = STPSolver(timeout=solver_timeout)
        config = SearchConfig(mode=SearchMode(mapped_mode), params=params)

        try:
            solutions = await asyncio.to_thread(
                solver.solve,
                cvc_code,
                config,
                algorithm_name=algorithm_name,
                branch_num=branch_num,
                round_num=round_num,
                analysis_type="linear"  # 线性分析
            )
        except STPTimeoutError as e:
            # 明确返回超时状态
            return UniversalAnalysisResponse(
                task_id=str(uuid.uuid4()),
                status=TaskStatus.SUCCESS,
                domain=AnalysisDomain.LINEAR,
                task_type=AnalysisTaskType.LINEAR_AUTO_SEARCH,
                execution_time=round(time.time() - start_time, 2),
                data={
                    "solve_status": SolveStatus.TIMEOUT,
                    "solutions": e.partial_results or [],
                    **_build_linear_summary(e.partial_results, branch_num, round_num),
                    "cvc_code": cvc_code,
                    "file_path": base_result.get("file_path"),
                    "weight_count": len(base_result.get("weights", [])),
                    "engine": "stp",
                    "analysis_type": "linear",
                    "timeout": True,
                },
                message=(
                    f"STP 求解超时（>{solver_timeout}s）"
                    f"，已找到 {len(e.partial_results)} 条路径"
                )
            )

        # 6. 构建响应
        solve_status = SolveStatus.SAT if solutions else SolveStatus.UNSAT
        execution_time = time.time() - start_time

        return UniversalAnalysisResponse(
            task_id=str(uuid.uuid4()),
            status=TaskStatus.SUCCESS,
            domain=AnalysisDomain.LINEAR,
            task_type=AnalysisTaskType.LINEAR_AUTO_SEARCH,
            execution_time=round(execution_time, 2),
            data={
                "solve_status": solve_status,
                "solutions": solutions or [],
                **_build_linear_summary(solutions, branch_num, round_num),
                "cvc_code": cvc_code,
                "file_path": base_result.get("file_path"),
                "weight_count": len(base_result.get("weights", [])),
                "engine": "stp",
                "analysis_type": "linear",
                # "所有路径"是否因撞上 limit 而提前停止（前端据此提示调大上限）
                "returned": len(solutions or []),
                "truncated": bool(getattr(solver, "last_all_sat_truncated", False)),
                "search_mode": mapped_mode,
            }
        )

    except ValueError as e:
        logger.warning(f"线性分析配置错误: {e}")
        raise HTTPException(status_code=400, detail=f"请求参数错误: {str(e)}")

    except RuntimeError as e:
        logger.error(f"线性分析求解错误: {e}")
        raise HTTPException(status_code=500, detail=f"求解失败: {str(e)}")

    except Exception as e:
        logger.exception("线性分析未捕获异常")
        raise HTTPException(status_code=500, detail=f"内部错误: {str(e)}")


@router.get("/search-modes")
async def list_search_modes():
    """列出注册的搜索模式与参数 schema，供前端渲染下拉框。"""
    return {"modes": SearchRegistry.info(), "aliases": SearchRegistry.aliases()}