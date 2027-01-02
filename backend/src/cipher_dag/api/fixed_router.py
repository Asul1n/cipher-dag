# backend/app/api/fixed_router.py
"""
Fixed 模式 API 路由

提供不可能差分和零相关线性分析端点
"""

import json
import uuid
import time
import asyncio
from loguru import logger
from fastapi import APIRouter, HTTPException, Body
from cipher_dag.services.analyzers.stp_impossible_analyzer import StpImpossibleAnalyzer
from cipher_dag.services.analyzers.stp_zero_correlation_analyzer import StpZeroCorrelationAnalyzer
from cipher_dag.services.solvers.stp_solver import STPSolver, STPTimeoutError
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


@router.post("/fixed/impossible", response_model=UniversalAnalysisResponse)
async def analyze_impossible_differential(payload: dict = Body(...)):
    """
    不可能差分分析端点

    功能：
    - 固定输入差分和输出差分
    - 验证该差分组合是否可能存在
    - 返回 SAT/UNSAT 结果

    请求格式：
    {
        "basicParams": {...},
        "roundFunction": {...},
        "inputDiff": "00000001",  # 或使用 inputBranches
        "outputDiff": "80000000", # 或使用 outputBranches
        "inputMode": "state"      # 或 "branch"
    }
    """
    start_time = time.time()

    try:
        basic_params = payload.get('basicParams', {})
        input_mode = payload.get('inputMode', 'state')

        logger.info(
            f"不可能差分分析请求: algo={basic_params.get('algorithmName', 'Unknown')}, "
            f"rounds={basic_params.get('roundNum', 1)}, "
            f"mode={input_mode}"
        )

        # 1. 创建不可能差分分析器
        analyzer = StpImpossibleAnalyzer(payload)

        # 2. 生成 CVC 约束
        base_result = await asyncio.to_thread(analyzer.parse)

        if not base_result or not base_result.get("cvc"):
            raise RuntimeError("CVC 约束生成失败：无有效输出")

        cvc_code = base_result["cvc"]
        logger.info(f"CVC 生成完成: {len(cvc_code)} 字符")

        # 3. 调用 STP 求解器（验证是否存在路径）
        algorithm_name = basic_params.get('algorithmName', 'Unknown')
        round_num = int(basic_params.get('roundNum', 1))
        branch_num = int(basic_params.get('branchNum', 4))

        solver_timeout = int(payload.get('solverConfig', {}).get('timeout', 120))
        solver = STPSolver(timeout=solver_timeout)
        config = SearchConfig(mode=SearchMode.SINGLE, params={})

        try:
            solutions = await asyncio.to_thread(
                solver.solve,
                cvc_code,
                config,
                algorithm_name=algorithm_name,
                branch_num=branch_num,
                round_num=round_num,
                analysis_type="differential"  # 不可能差分分析
            )
        except STPTimeoutError:
            # 超时无法判定不可能差分，返回明确的超时状态
            return UniversalAnalysisResponse(
                task_id=str(uuid.uuid4()),
                status=TaskStatus.SUCCESS,
                domain=AnalysisDomain.DIFFERENTIAL,
                task_type=AnalysisTaskType.DIFF_IMPOSSIBLE,
                execution_time=round(time.time() - start_time, 2),
                data={
                    "solve_status": SolveStatus.TIMEOUT,
                    "is_impossible": False,
                    "input_diff": base_result.get("input_diff"),
                    "output_diff": base_result.get("output_diff"),
                    "solutions": [],
                    "cvc_code": cvc_code,
                    "file_path": base_result.get("file_path"),
                    "engine": "stp",
                    "analysis_type": "impossible_differential",
                    "timeout": True,
                },
                message=f"STP 求解超时（>{solver_timeout}s），无法判定该差分组合是否为不可能差分"
            )

        # 4. 构建响应
        # SAT = 存在路径 = 不是不可能差分
        # UNSAT = 不存在路径 = 是不可能差分
        solve_status = SolveStatus.SAT if solutions else SolveStatus.UNSAT
        execution_time = time.time() - start_time

        # 5. 解析结果
        is_impossible = (solve_status == SolveStatus.UNSAT)

        return UniversalAnalysisResponse(
            task_id=str(uuid.uuid4()),
            status=TaskStatus.SUCCESS,
            domain=AnalysisDomain.DIFFERENTIAL,
            task_type=AnalysisTaskType.DIFF_IMPOSSIBLE,
            execution_time=round(execution_time, 2),
            data={
                "solve_status": solve_status,
                "is_impossible": is_impossible,
                "input_diff": base_result.get("input_diff"),
                "output_diff": base_result.get("output_diff"),
                "solutions": solutions or [],
                "cvc_code": cvc_code,
                "file_path": base_result.get("file_path"),
                "engine": "stp",
                "analysis_type": "impossible_differential"
            }
        )

    except ValueError as e:
        logger.warning(f"不可能差分分析配置错误: {e}")
        raise HTTPException(status_code=400, detail=f"请求参数错误: {str(e)}")

    except RuntimeError as e:
        logger.error(f"不可能差分分析求解错误: {e}")
        raise HTTPException(status_code=500, detail=f"求解失败: {str(e)}")

    except Exception as e:
        logger.exception("不可能差分分析未捕获异常")
        raise HTTPException(status_code=500, detail=f"内部错误: {str(e)}")


@router.post("/fixed/zero-correlation", response_model=UniversalAnalysisResponse)
async def analyze_zero_correlation(payload: dict = Body(...)):
    """
    零相关线性分析端点

    功能：
    - 固定输入掩码和输出掩码
    - 验证是否存在零相关特征
    - 返回 SAT/UNSAT 结果

    请求格式：
    {
        "basicParams": {...},
        "roundFunction": {...},
        "zeroCorrelationConfig": {
            "inputMask": "00000001",    # 或使用 inputBranches
            "outputMask": "00000000",   # 或使用 outputBranches
            "inputMode": "state"        # 或 "branch"
        }
    }
    """
    start_time = time.time()

    try:
        basic_params = payload.get('basicParams', {})
        zero_corr_config = payload.get('zeroCorrelationConfig', {})
        input_mode = zero_corr_config.get('inputMode', 'state')

        logger.info(
            f"零相关分析请求: algo={basic_params.get('algorithmName', 'Unknown')}, "
            f"rounds={basic_params.get('roundNum', 1)}, "
            f"mode={input_mode}"
        )

        # 1. 创建零相关分析器
        analyzer = StpZeroCorrelationAnalyzer(payload)

        # 2. 生成 CVC 约束
        base_result = await asyncio.to_thread(analyzer.parse)

        if not base_result or not base_result.get("cvc"):
            raise RuntimeError("CVC 约束生成失败：无有效输出")

        cvc_code = base_result["cvc"]
        logger.info(f"CVC 生成完成: {len(cvc_code)} 字符")

        # 3. 调用 STP 求解器
        algorithm_name = basic_params.get('algorithmName', 'Unknown')
        round_num = int(basic_params.get('roundNum', 1))
        branch_num = int(basic_params.get('branchNum', 4))

        solver_timeout = int(payload.get('solverConfig', {}).get('timeout', 120))
        solver = STPSolver(timeout=solver_timeout)
        config = SearchConfig(mode=SearchMode.SINGLE, params={})

        try:
            solutions = await asyncio.to_thread(
                solver.solve,
                cvc_code,
                config,
                algorithm_name=algorithm_name,
                branch_num=branch_num,
                round_num=round_num,
                analysis_type="linear"  # 零相关分析（线性）
            )
        except STPTimeoutError:
            # 超时无法判定零相关，返回明确的超时状态
            return UniversalAnalysisResponse(
                task_id=str(uuid.uuid4()),
                status=TaskStatus.SUCCESS,
                domain=AnalysisDomain.LINEAR,
                task_type=AnalysisTaskType.LINEAR_ZERO_CORRELATION,
                execution_time=round(time.time() - start_time, 2),
                data={
                    "solve_status": SolveStatus.TIMEOUT,
                    "is_zero_correlation": False,
                    "input_mask": analyzer.input_mask,
                    "output_mask": analyzer.output_mask,
                    "solutions": [],
                    "cvc_code": cvc_code,
                    "weights": base_result.get("weights", []),
                    "file_path": base_result.get("file_path"),
                    "engine": "stp",
                    "analysis_type": "zero_correlation_linear",
                    "timeout": True,
                },
                message=f"STP 求解超时（>{solver_timeout}s），无法判定该线性掩码组合是否为零相关"
            )

        # 4. 构建响应
        solve_status = SolveStatus.SAT if solutions else SolveStatus.UNSAT
        execution_time = time.time() - start_time

        # 5. 解析结果
        is_zero_correlation = (solve_status == SolveStatus.SAT)

        return UniversalAnalysisResponse(
            task_id=str(uuid.uuid4()),
            status=TaskStatus.SUCCESS,
            domain=AnalysisDomain.LINEAR,
            task_type=AnalysisTaskType.LINEAR_ZERO_CORRELATION,
            execution_time=round(execution_time, 2),
            data={
                "solve_status": solve_status,
                "is_zero_correlation": is_zero_correlation,
                "input_mask": analyzer.input_mask,
                "output_mask": analyzer.output_mask,
                "solutions": solutions or [],
                "cvc_code": cvc_code,
                "weights": base_result.get("weights", []),
                "file_path": base_result.get("file_path"),
                "engine": "stp",
                "analysis_type": "zero_correlation_linear"
            }
        )

    except ValueError as e:
        logger.warning(f"零相关分析配置错误: {e}")
        raise HTTPException(status_code=400, detail=f"请求参数错误: {str(e)}")

    except RuntimeError as e:
        logger.error(f"零相关分析求解错误: {e}")
        raise HTTPException(status_code=500, detail=f"求解失败: {str(e)}")

    except Exception as e:
        logger.exception("零相关分析未捕获异常")
        raise HTTPException(status_code=500, detail=f"内部错误: {str(e)}")