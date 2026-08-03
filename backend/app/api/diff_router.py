import json
import uuid
import time
import asyncio
from loguru import logger
from fastapi import APIRouter, HTTPException, Depends, Body
from services.analyzer.stp_diff_analyzer import StpDiffAnalyzer
from services.solvers.stp_solver import STPSolver
from schemas.algrithm_model import CipherRequest
from schemas.analysis_schema import AnalysisResponse, SearchConfig, SearchMode, UniversalAnalysisResponse, TaskStatus, AnalysisTaskType, AnalysisDomain, SolveStatus

router = APIRouter()

@router.post("/differential", response_model=UniversalAnalysisResponse)
async def analyze_differential(payload: CipherRequest = Body(...)):
    """
    接收前端导出的完整图数据，进行差分分析。
    """
    start_time = time.time()

    try:
        logger.info(
            f"差分分析请求: algo={payload.basicParams.algorithmName}, "
            f"rounds={payload.basicParams.roundNum}, "
            f"branches={payload.basicParams.branchNum}"
        )

        # 提取搜索配置
        mode_str = getattr(payload.basicParams, 'searchMode', 'single') 
        params = getattr(payload.basicParams, 'modeParams', {})

        # 1. 初始化分析引擎 (传入已转换 inputNames 的 payload)
        analyzer = StpDiffAnalyzer(payload)
        
        # 2. 执行分析逻辑（生成代码 -> 调用求解器 -> 解析结果）
        base_result = await asyncio.to_thread(analyzer.parse)

        if not base_result or not base_result.get("cvc"):
            raise RuntimeError("CVC 约束生成失败：无有效输出")
        
        cvc_code = base_result["cvc"]
        logger.info(f"CVC 生成完成: {len(cvc_code)} 字符, "
                   f"权重变量={len(base_result.get('weights', []))}")

        solver = STPSolver()
        config = SearchConfig(mode=SearchMode(mode_str), params=params)
        
        solutions = await asyncio.to_thread(solver.solve, cvc_code, config)
        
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
                "weight_count": len(base_result.get("weights", []))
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