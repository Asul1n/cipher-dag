# backend/app/api/linear_router.py
import json
import uuid
import time
import asyncio
from loguru import logger
from fastapi import APIRouter, HTTPException, Body
from services.analyzers.stp_linear_analyzer import StpLinearAnalyzer
from services.solvers.stp_solver import STPSolver, STPTimeoutError
from schemas.analysis_schema import (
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

        # 4. 映射搜索模式
        mode_mapping = {
            'single': 'single',
            'optimal': 'optimal',
            'best': 'optimal',      # 最佳路径 -> optimal
            'all_sat': 'all_sat',
            'all': 'all_sat',       # 所有路径 -> all_sat
            'fixed': 'single'
        }
        mapped_mode = mode_mapping.get(mode_str, 'single')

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
                "cvc_code": cvc_code,
                "file_path": base_result.get("file_path"),
                "weight_count": len(base_result.get("weights", [])),
                "engine": "stp",
                "analysis_type": "linear"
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