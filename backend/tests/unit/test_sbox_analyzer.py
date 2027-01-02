"""
S-box 分析器单元测试
"""
import pytest
import numpy as np


def test_sbox_analyzer_initialization():
    """测试分析器初始化"""
    from cipher_dag.services.sbox.analyzer import SBoxAnalyzer

    table = [0, 1, 2, 3]
    analyzer = SBoxAnalyzer(table)

    assert analyzer.n == 4
    assert analyzer.m == 2


def test_ddt_generation():
    """测试 DDT 表生成"""
    from cipher_dag.services.sbox.analyzer import SBoxAnalyzer

    # 简单的 2-bit S-box
    table = [3, 0, 1, 2]
    analyzer = SBoxAnalyzer(table)
    ddt = analyzer.get_ddt()

    assert ddt.shape == (4, 4)
    assert ddt[0, 0] == 4  # 零差分总是出现 n 次


def test_lat_generation():
    """测试 LAT 表生成"""
    from cipher_dag.services.sbox.analyzer import SBoxAnalyzer

    table = [0, 1, 2, 3]  # 恒等置换
    analyzer = SBoxAnalyzer(table)
    lat = analyzer.get_lat()

    assert lat.shape == (4, 4)


def test_aes_sbox_properties():
    """测试 AES S-box 的已知性质"""
    from cipher_dag.services.sbox.analyzer import SBoxAnalyzer
    from cipher_dag.services.sbox.presets import SBoxPresets

    aes_table = SBoxPresets.get('aes')
    analyzer = SBoxAnalyzer(aes_table)

    # AES S-box 的已知值
    assert analyzer.nonlinearity() == 112
    assert analyzer.differential_uniformity() == 4


def test_analyze_method():
    """测试完整分析方法"""
    from cipher_dag.services.sbox.analyzer import SBoxAnalyzer

    table = list(range(16))
    analyzer = SBoxAnalyzer(table)
    result = analyzer.analyze()

    assert 'nonlinearity' in result
    assert 'differential_uniformity' in result
    assert 'ddt' in result
    assert 'lat' in result