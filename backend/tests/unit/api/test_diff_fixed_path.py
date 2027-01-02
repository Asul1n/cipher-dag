"""diff_router /differential 固定路径模式 API 测试。"""
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from cipher_dag.main import app

client = TestClient(app)


def _fixed_payload():
    return {
        'basicParams': {
            'algorithmName': 'T', 'roundNum': 2, 'blockSize': 64,
            'branchNum': 2, 'roundFunction': 'F',
        },
        'roundFunction': {'nodes': [], 'edges': []},
        'mode': 'fixed',
        'isLastRoundDifferent': False,
        'domain': 'differential',
        'inputMode': 'branch',
        'inputDiff': ['0x1', '0x2'],
        'outputDiff': ['0x0', '0x8'],
        'solverConfig': {'engine': 'stp', 'timeout': 30},
    }


class TestFixedPathEndpoint:
    def test_mode_fixed_dispatches_handler(self):
        """mode='fixed' 时返回固定路径结果结构与 task_type=diff_fixed_path。"""
        fake_result = {
            'engine': 'stp', 'domain': 'differential',
            'solve_status': 'sat', 'total_probability': 4.66e-10,
            'probability_power2': '2^-31.00', 'trail_count': 2,
            'is_impossible': False, 'solutions': [], 'timeout': False,
        }
        with patch('cipher_dag.services.fixed_path.run_fixed_path', return_value=fake_result) as mock_run:
            resp = client.post('/analyze/differential', json=_fixed_payload())

        assert resp.status_code == 200
        mock_run.assert_called_once()
        data = resp.json()['data']
        assert data['solve_status'] == 'sat'
        assert data['total_probability'] == pytest.approx(4.66e-10)
        assert resp.json()['task_type'] == 'diff_fixed_path'

    def test_mode_fixed_missing_diff_returns_400(self):
        """handler 抛 ValueError → 400。"""
        with patch('cipher_dag.services.fixed_path.run_fixed_path',
                   side_effect=ValueError("固定路径差分需要提供 inputDiff 和 outputDiff")):
            resp = client.post('/analyze/differential', json=_fixed_payload())

        assert resp.status_code == 400
