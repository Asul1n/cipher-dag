import json
import uuid
import time
import asyncio
from loguru import logger
from fastapi import APIRouter, HTTPException, Depends, Body
from cipher_dag.services.analyzers.stp_diff_analyzer import StpDiffAnalyzer
from cipher_dag.services.analyzers.unified_diff_analyzer import UnifiedDiffAnalyzer
from cipher_dag.services.solvers.stp_solver import STPSolver, STPTimeoutError
from cipher_dag.services.solvers.search_registry import SearchContext, SearchRegistry
from cipher_dag.schemas.algrithm_model import CipherRequest
from cipher_dag.schemas.analysis_schema import AnalysisResponse, SearchConfig, SearchMode, UniversalAnalysisResponse, TaskStatus, AnalysisTaskType, AnalysisDomain, SolveStatus
from typing import Optional, List, Dict, Any
from pydantic import BaseModel

router = APIRouter()


class DifferentialAnalysisRequest(BaseModel):
    """差分分析请求（扩展版）"""
    basicParams: dict
    roundFunction: dict
    mode: str = 'single'  # 修正：使用有效的 SearchMode 值
    solverConfig: Optional[dict] = None


@router.post("/differential", response_model=UniversalAnalysisResponse)
async def analyze_differential(payload: dict = Body(...)):
    """
    接收前端导出的完整图数据，进行差分分析。
    支持选择 STP 或 MILP 引擎。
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
                domain=AnalysisDomain.DIFFERENTIAL,
                task_type=AnalysisTaskType.DIFF_FIXED_PATH,
                execution_time=round(time.time() - start_time, 2),
                data=result_data,
            )

        # 提取求解器配置
        solver_config = payload.get('solverConfig', {})
        target_engine = solver_config.get('engine', 'stp')

        basic_params = payload.get('basicParams', {})
        round_function = payload.get('roundFunction', {})

        # 提取约束数据（新增）
        constraints = payload.get('constraints', [])

        logger.info(
            f"差分分析请求: algo={basic_params.get('algorithmName', 'Unknown')}, "
            f"rounds={basic_params.get('roundNum', 1)}, "
            f"engine={target_engine}, "
            f"constraints={len(constraints)}"  # 新增
        )

        # 根据引擎选择分析器
        if target_engine == 'milp':
            # 使用统一分析器（MILP 模式）
            analyzer = UnifiedDiffAnalyzer(payload, solver_config)

            # 传递约束数据（新增）
            if constraints:
                analyzer.set_constraints(constraints)

            result = await asyncio.to_thread(analyzer.analyze)

            execution_time = time.time() - start_time

            return UniversalAnalysisResponse(
                task_id=str(uuid.uuid4()),
                status=TaskStatus.SUCCESS if result.get('status') == 'success' else TaskStatus.ERROR,
                domain=AnalysisDomain.DIFFERENTIAL,
                task_type=AnalysisTaskType.DIFF_AUTO_SEARCH,
                execution_time=round(execution_time, 2),
                data=result.get('data', {}),
                message=result.get('message')
            )
        else:
            # 使用现有 STP 分析器（保持兼容）
            # 转换 payload 为 CipherRequest 格式
            from cipher_dag.schemas.algrithm_model import CipherRequest
            cipher_request = CipherRequest(**payload)

            analyzer = StpDiffAnalyzer(cipher_request)

            # 传递约束数据（新增）
            if constraints:
                analyzer.set_user_constraints(constraints)

            base_result = await asyncio.to_thread(analyzer.parse)

            if not base_result or not base_result.get("cvc"):
                raise RuntimeError("CVC 约束生成失败：无有效输出")

            cvc_code = base_result["cvc"]
            logger.info(f"CVC 生成完成: {len(cvc_code)} 字符, "
                       f"权重变量={len(base_result.get('weights', []))}")

            # 提取搜索配置
            mode_str = payload.get('mode', 'single')

            mode_str = payload.get('mode', 'single')
            canonical = SearchRegistry.canonical(mode_str)
            if not SearchRegistry.is_registered(canonical):
                logger.warning(f"未知搜索模式 '{mode_str}'，回退 single")
                canonical = 'single'
            mapped_mode = canonical

            params = solver_config if solver_config else {}

            # 提取算法参数用于保存结果
            algorithm_name = basic_params.get('algorithmName', 'Unknown')
            round_num = int(basic_params.get('roundNum', 1))
            branch_num = int(basic_params.get('branchNum', 4))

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
                    round_num=round_num
                )
            except STPTimeoutError as e:
                # 明确返回超时状态，而非把超时当作解集/无解处理
                return UniversalAnalysisResponse(
                    task_id=str(uuid.uuid4()),
                    status=TaskStatus.SUCCESS,
                    domain=AnalysisDomain.DIFFERENTIAL,
                    task_type=AnalysisTaskType.DIFF_AUTO_SEARCH,
                    execution_time=round(time.time() - start_time, 2),
                    data={
                        "solve_status": SolveStatus.TIMEOUT,
                        "solutions": e.partial_results or [],
                        "cvc_code": cvc_code,
                        "file_path": base_result.get("file_path"),
                        "weight_count": len(base_result.get("weights", [])),
                        "engine": "stp",
                        "timeout": True,
                    },
                    message=(
                        f"STP 求解超时（>{solver_timeout}s）"
                        f"，已找到 {len(e.partial_results)} 条路径"
                    )
                )

            solve_status = SolveStatus.SAT if solutions else SolveStatus.UNSAT
            execution_time = time.time() - start_time

            return UniversalAnalysisResponse(
                task_id=str(uuid.uuid4()),
                status=TaskStatus.SUCCESS,
                domain=AnalysisDomain.DIFFERENTIAL,
                task_type=AnalysisTaskType.DIFF_AUTO_SEARCH,
                execution_time=round(execution_time, 2),
                data={
                    "solve_status": solve_status,
                    "solutions": solutions or [],
                    "cvc_code": cvc_code,
                    "file_path": base_result.get("file_path"),
                    "weight_count": len(base_result.get("weights", [])),
                    "engine": "stp",
                    # "所有路径"是否因撞上 limit 而提前停止（前端据此提示调大上限）
                    "returned": len(solutions or []),
                    "truncated": bool(getattr(solver, "last_all_sat_truncated", False)),
                    "search_mode": mapped_mode,
                }
            )

    except ValueError as e:
        # 配置错误：如矩阵格式错误、分支数不匹配、参数缺失
        logger.warning(f"差分分析配置错误: {e}")
        raise HTTPException(status_code=400, detail=f"请求参数错误: {str(e)}")

    except RuntimeError as e:
        # 求解器错误：STP 未安装、CVC 语法错误、超时等
        logger.error(f"差分分析求解错误: {e}")
        raise HTTPException(status_code=500, detail=f"求解失败: {str(e)}")

    except Exception as e:
        logger.exception("差分分析未捕获异常")
        raise HTTPException(status_code=500, detail=f"内部错误: {str(e)}")