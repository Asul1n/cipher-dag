"""
DLCT (Double Linear Characteristics Table) Analysis Router

This module provides API endpoints for DLCT analysis of cryptographic algorithms.
DLCT is a cryptanalysis technique for analyzing dual linear constraints in cipher structures.
"""

import time
import asyncio
import uuid
from loguru import logger
from fastapi import APIRouter, HTTPException, Body
from typing import List, Dict, Any

from cipher_dag.schemas.dlct_schema import (
    DLCTAnalysisRequest,
    DLCTAnalysisResponse,
    DLCTValuePair,
    DLCTComputationMethod
)
from cipher_dag.services.dlct.dlct_analyzer import DLCTAnalyzer
from cipher_dag.services.dlct.exceptions import (
    DLCTValidationError,
    DLCTComputationError,
    DLCTTimeoutError,
    DLCTResourceError
)
from cipher_dag.services.dlct.base_dlct_computer import DLCTResult
from cipher_dag.services.dlct.presets import list_presets, get_preset

router = APIRouter(tags=["DLCT Analysis"])


@router.post("/dlct", response_model=DLCTAnalysisResponse)
async def analyze_dlct(request: DLCTAnalysisRequest = Body(...)):
    """
    DLCT analysis main endpoint.

    Performs DLCT (Double Linear Characteristics Table) analysis on the provided
    cipher structure using the specified computation method.

    Args:
        request: DLCT analysis request containing:
            - basicParams: Algorithm parameters (algorithmName, roundNum, blockSize, branchNum)
            - roundFunction: Graph structure (nodes, edges)
            - analysisScope: Analysis scope (sbox/round/multi_round)
            - computationMethod: Computation method (walsh/structural/milp/auto)
            - biasThreshold: Minimum bias threshold for filtering results
            - maxResults: Maximum number of results to return
            - specificQuery: Optional specific delta/lambda query
            - solverConfig: Solver configuration parameters

    Returns:
        DLCTAnalysisResponse containing analysis results and metadata

    Raises:
        HTTPException: 400 for validation errors
        HTTPException: 408 for timeout errors
        HTTPException: 503 for resource errors
        HTTPException: 500 for computation errors
    """
    start_time = time.time()
    task_id = str(uuid.uuid4())

    try:
        logger.info(
            f"DLCT analysis request: task_id={task_id}, "
            f"algo={request.basicParams.get('algorithmName', 'Unknown')}, "
            f"rounds={request.basicParams.get('roundNum', 1)}, "
            f"method={request.computationMethod.value}, "
            f"scope={request.analysisScope.value}"
        )

        # Initialize analyzer with solver config
        analyzer = DLCTAnalyzer(request.solverConfig)

        # Prepare kwargs for analysis
        kwargs = {
            'bias_threshold': request.biasThreshold,
            'max_results': request.maxResults,
            'analysis_scope': request.analysisScope.value,
            'structured_config': request.structuredConfig.model_dump() if request.structuredConfig else None,
        }

        # Add specific query parameters if provided
        if request.specificQuery:
            kwargs['delta'] = request.specificQuery.get('delta')
            kwargs['lambda_mask'] = request.specificQuery.get('lambda_mask')

        # Prepare payload
        payload = {
            'basicParams': request.basicParams,
            'roundFunction': request.roundFunction,
            'structuredConfig': request.structuredConfig.model_dump() if request.structuredConfig else None,
        }

        # Execute analysis asynchronously
        result = await asyncio.to_thread(
            analyzer.analyze,
            payload,
            method=request.computationMethod.value,
            **kwargs
        )

        # Check if analysis was successful
        if not result.success:
            logger.error(f"DLCT analysis failed: {result.error_message}")
            raise DLCTComputationError(
                result.error_message or "Unknown computation error"
            )

        # Convert result to response
        execution_time = time.time() - start_time

        response = _convert_result_to_response(
            result=result,
            task_id=task_id,
            computation_method=request.computationMethod.value,
            analysis_scope=request.analysisScope.value,
            execution_time=execution_time,
            bias_threshold=request.biasThreshold
        )

        logger.info(
            f"DLCT analysis completed: task_id={task_id}, "
            f"method={response.computationMethod}, "
            f"pairs={len(response.highBiasPairs)}, "
            f"time={execution_time:.2f}s"
        )

        return response

    except DLCTValidationError as e:
        logger.warning(f"DLCT validation error: {e}")
        raise HTTPException(status_code=400, detail=str(e))

    except DLCTTimeoutError as e:
        logger.error(f"DLCT timeout error: {e}")
        raise HTTPException(status_code=408, detail=str(e))

    except DLCTResourceError as e:
        logger.error(f"DLCT resource error: {e}")
        raise HTTPException(status_code=503, detail=str(e))

    except DLCTComputationError as e:
        logger.error(f"DLCT computation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

    except ValueError as e:
        logger.warning(f"DLCT parameter error: {e}")
        raise HTTPException(status_code=400, detail=f"Invalid parameter: {str(e)}")

    except Exception as e:
        logger.exception(f"DLCT unexpected error: {e}")
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")


@router.get("/dlct/methods")
async def get_dlct_methods():
    """
    Get supported DLCT computation methods.

    Returns a list of available computation methods with their descriptions
    and applicable scenarios.

    Returns:
        List of dictionaries containing:
            - name: Method name
            - displayName: Human-readable method name
            - description: Detailed method description
            - applicableScenarios: List of scenarios where this method is suitable
    """
    analyzer = DLCTAnalyzer()

    methods = []
    supported_methods = analyzer.get_supported_methods()

    method_info = {
        'auto': {
            'displayName': 'Automatic Selection',
            'description': 'Automatically select the most appropriate method based on cipher structure and parameters',
            'applicableScenarios': [
                'General-purpose analysis',
                'Unknown cipher characteristics',
                'First-time analysis of a new cipher'
            ]
        },
        'walsh': {
            'displayName': 'Walsh-Hadamard Transform',
            'description': 'Compute DLCT using Walsh-Hadamard transform. Optimal for small-scale components (blockSize ≤ 16)',
            'applicableScenarios': [
                'Small block ciphers (≤ 16 bits)',
                'S-box analysis',
                'Exact computation required'
            ]
        },
        'structural': {
            'displayName': 'Structural Decomposition',
            'description': 'Decompose DLCT computation using cipher structure. Best for SPN structures with S-boxes',
            'applicableScenarios': [
                'SPN (Substitution-Permutation Network) ciphers',
                'Ciphers with multiple S-boxes',
                'Standard cipher structures'
            ]
        },
        'milp': {
            'displayName': 'MILP Optimization',
            'description': 'Use Mixed Integer Linear Programming for DLCT analysis. Suitable for large-scale or multi-round analysis',
            'applicableScenarios': [
                'Large block ciphers (> 16 bits)',
                'Multi-round analysis',
                'Complex cipher structures',
                'Automatic optimal trail search'
            ]
        }
    }

    for method in supported_methods:
        if method in method_info:
            info = method_info[method]
            methods.append({
                'name': method,
                'displayName': info['displayName'],
                'description': info['description'],
                'applicableScenarios': info['applicableScenarios']
            })

    return methods


@router.get("/dlct/presets")
async def get_dlct_presets():
    """
    Get built-in DLCT demo presets.

    Returns a list of preset dictionaries, each containing a structured
    config ready for DLCT analysis.
    """
    presets = []
    for preset_id in list_presets():
        preset = get_preset(preset_id)
        presets.append({
            'id': preset_id,
            'name': preset['name'],
            'structure': preset['structure'],
            'description': preset['description'],
            'basicParams': preset['basicParams'],
            'structuredConfig': preset['structuredConfig'],
        })
    return presets


def _convert_result_to_response(
    result: DLCTResult,
    task_id: str,
    computation_method: str,
    analysis_scope: str,
    execution_time: float,
    bias_threshold: float
) -> DLCTAnalysisResponse:
    """
    Convert DLCTResult to DLCTAnalysisResponse.

    This function transforms the internal DLCTResult object into the
    API response format, including:
    - Converting high bias pairs to DLCTValuePair format
    - Adding hexadecimal representations
    - Adding rankings
    - Extracting metadata

    Args:
        result: DLCTResult from the analyzer
        task_id: Unique task identifier
        computation_method: Computation method used
        analysis_scope: Analysis scope
        execution_time: Execution time in seconds
        bias_threshold: Bias threshold used for filtering

    Returns:
        DLCTAnalysisResponse object
    """
    # Extract high bias pairs: prefer metadata, fallback to result.trail
    # (各 DLCT 计算机把高偏差对存放在 result.trail；metadata 里的是兼容旧路径)
    high_bias_pairs_data = result.metadata.get('high_bias_pairs', [])
    if not high_bias_pairs_data and 'highBiasPairs' in result.metadata:
        high_bias_pairs_data = result.metadata['highBiasPairs']
    if not high_bias_pairs_data and result.trail:
        high_bias_pairs_data = result.trail

    # Convert to DLCTValuePair list with ranking
    high_bias_pairs = []
    for rank, pair_data in enumerate(high_bias_pairs_data, start=1):
        delta = pair_data.get('delta', pair_data.get('input', 0))
        lambda_mask = pair_data.get(
            'lambda',
            pair_data.get('lambda_mask', pair_data.get('output', 0))
        )
        dlct_value = pair_data.get('dlct_value', pair_data.get('dlctValue', 0.0))
        normalized_bias = pair_data.get(
            'normalized_bias',
            pair_data.get('normalizedBias', abs(dlct_value))
        )

        # Create DLCTValuePair
        pair = DLCTValuePair(
            delta=delta,
            lambdaMask=lambda_mask,
            deltaHex=f"0x{delta:x}",
            lambdaHex=f"0x{lambda_mask:x}",
            dlctValue=dlct_value,
            normalizedBias=normalized_bias,
            rank=rank,
            decomposition=pair_data.get('decomposition')
        )
        high_bias_pairs.append(pair)

    # Extract DLCT table if available
    dlct_table = result.metadata.get('dlct_table', result.metadata.get('dlctTable'))

    # Extract intermediate results
    intermediate_results = result.metadata.get('intermediate_results')

    # Build metadata
    metadata = {
        'algorithmName': result.metadata.get('algorithmName', result.metadata.get('algorithm_name', 'Unknown')),
        'roundNum': result.metadata.get('roundNum', result.metadata.get('round_num', 1)),
        'blockSize': result.metadata.get('blockSize', result.metadata.get('block_size', 32)),
        'branchNum': result.metadata.get('branchNum', result.metadata.get('branch_num', 4)),
        'totalPairs': len(high_bias_pairs),
        'biasThreshold': bias_threshold,
        'weight': result.weight,
        'probability': result.probability
    }

    # Determine actual computation method used (may differ from requested if 'auto' was used)
    actual_method = result.metadata.get('method', computation_method)

    # Build method selection info
    method_selection = None
    detected_structure = result.metadata.get('structure')
    recommended = result.metadata.get('recommended_method', computation_method)
    reasoning = result.metadata.get('reasoning', '')
    if detected_structure is not None or recommended is not None:
        method_selection = {
            'detectedStructure': detected_structure or 'unknown',
            'recommendedMethod': recommended,
            'reasoning': reasoning,
        }

    return DLCTAnalysisResponse(
        taskId=task_id,
        status="success",
        computationMethod=actual_method,
        analysisScope=analysis_scope,
        executionTime=round(execution_time, 2),
        dlctTable=dlct_table,
        highBiasPairs=high_bias_pairs,
        intermediateResults=intermediate_results,
        methodSelection=method_selection,
        metadata=metadata
    )