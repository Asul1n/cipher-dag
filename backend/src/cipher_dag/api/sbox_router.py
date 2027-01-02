"""
S-box API 路由
"""
from fastapi import APIRouter, HTTPException
from cipher_dag.schemas.sbox_api_schema import (
    SBoxAnalyzeRequest,
    SBoxAnalyzeResponse,
    PresetListResponse,
    PresetDetailResponse,
    PresetInfo,
)
from cipher_dag.services.sbox.analyzer import SBoxAnalyzer
from cipher_dag.services.sbox.presets import SBoxPresets
from loguru import logger

router = APIRouter(prefix="/sbox", tags=["S-box"])


@router.post("/analyze", response_model=SBoxAnalyzeResponse)
async def analyze_sbox(request: SBoxAnalyzeRequest):
    """
    分析自定义 S 盒的密码学性质

    返回非线性度、差分均匀度、DDT 和 LAT 表
    """
    try:
        # 推断位宽
        table = request.table
        bitwidth = request.bitwidth

        # 自动推断位宽（如果不是显式提供）
        if bitwidth is None:
            import math
            table_len = len(table)
            if table_len == 0:
                raise HTTPException(
                    status_code=400,
                    detail="置换表不能为空"
                )
            inferred_bitwidth = int(math.log2(table_len))
            if 2 ** inferred_bitwidth != table_len:
                raise HTTPException(
                    status_code=400,
                    detail=f"表长度 {table_len} 不是 2 的幂次，无法推断位宽"
                )
            bitwidth = inferred_bitwidth

        # 验证表长度
        expected_size = 2 ** bitwidth
        if len(table) != expected_size:
            raise HTTPException(
                status_code=400,
                detail=f"表长度 {len(table)} 与位宽 {bitwidth} 不匹配（期望 {expected_size}）"
            )

        # 验证值范围
        for i, val in enumerate(table):
            if not (0 <= val < expected_size):
                raise HTTPException(
                    status_code=400,
                    detail=f"索引 {i} 的值 {val} 超出范围 [0, {expected_size - 1}]"
                )

        # 验证唯一性（必须是有效置换）
        if len(set(table)) != expected_size:
            raise HTTPException(
                status_code=400,
                detail="置换表存在重复值，不是有效的置换"
            )

        # 执行分析
        analyzer = SBoxAnalyzer(table)
        result = analyzer.analyze()

        logger.info(f"S-box 分析完成: 非线性度={result['nonlinearity']}, "
                   f"差分均匀度={result['differential_uniformity']}")

        return SBoxAnalyzeResponse(**result)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"S-box 分析失败: {e}")
        raise HTTPException(status_code=500, detail=f"分析失败: {str(e)}")


@router.get("/presets", response_model=PresetListResponse)
async def list_presets():
    """
    获取所有可用的预设 S 盒列表
    """
    try:
        presets_metadata = SBoxPresets.list_all()

        presets = {}
        for name, meta in presets_metadata.items():
            presets[name] = PresetInfo(
                name=meta['name'],
                bitwidth=meta['bitwidth'],
                description=meta['description'],
                nonlinearity=meta.get('nonlinearity'),
                differential_uniformity=meta.get('differential_uniformity'),
            )

        logger.info(f"获取预设列表成功: {len(presets)} 个预设")
        return PresetListResponse(presets=presets)

    except Exception as e:
        logger.error(f"获取预设列表失败: {e}")
        raise HTTPException(status_code=500, detail="无法获取预设列表")


@router.get("/presets/{preset_name}", response_model=PresetDetailResponse)
async def get_preset(preset_name: str):
    """
    获取指定预设 S 盒的详细信息

    包括置换表和密码学分析结果
    """
    try:
        # 获取预设表
        table = SBoxPresets.get(preset_name)
        metadata = SBoxPresets.get_metadata(preset_name)

        # DES S-boxes are 6→4 bit (special case, cannot use standard analyzer)
        # They are stored as 4x16 2D arrays
        if preset_name.startswith('des_'):
            # For DES S-boxes, return basic info without DDT/LAT analysis
            # DES S-boxes are not standard n->n bit S-boxes
            analysis = SBoxAnalyzeResponse(
                nonlinearity=metadata.get('nonlinearity', 0),
                differential_uniformity=metadata.get('differential_uniformity', 0),
                ddt=[],
                lat=[]
            )
            # Flatten the 2D DES table for API response
            flat_table = []
            for row in table:
                flat_table.extend(row)
            table = flat_table
        else:
            # 执行分析
            analyzer = SBoxAnalyzer(table)
            analysis_result = analyzer.analyze()
            analysis = SBoxAnalyzeResponse(**analysis_result)

        logger.info(f"获取预设详情成功: {preset_name}")

        return PresetDetailResponse(
            name=metadata['name'],
            bitwidth=metadata['bitwidth'],
            table=table,
            description=metadata['description'],
            analysis=analysis
        )

    except ValueError as e:
        logger.warning(f"预设不存在: {preset_name}")
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"获取预设详情失败: {e}")
        raise HTTPException(status_code=500, detail="无法获取预设详情")