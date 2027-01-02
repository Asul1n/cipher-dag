# backend/tests/test_stp_linear_vm.py
import pytest
from cipher_dag.services.vm.stp_linear_vm import StpLinearVM


def test_vm_init():
    """Test StpLinearVM initialization"""
    vm = StpLinearVM()

    assert vm.variables == {}
    assert vm.round_vars == {}
    assert vm.fixed_values == {}


def test_register_variable():
    """Test variable registration"""
    vm = StpLinearVM()

    vm.register_variable("input_mask_1_r1", 1, "input", 1)

    assert "input_mask_1_r1" in vm.variables
    assert vm.variables["input_mask_1_r1"]["round"] == 1
    assert vm.variables["input_mask_1_r1"]["type"] == "input"
    assert vm.variables["input_mask_1_r1"]["branch"] == 1
    assert vm.is_fixed("input_mask_1_r1") is False


def test_round_indexing():
    """Test variables indexed by round"""
    vm = StpLinearVM()

    vm.register_variable("input_mask_1_r1", 1, "input", 1)
    vm.register_variable("output_mask_1_r1", 1, "output", 1)
    vm.register_variable("input_mask_1_r2", 2, "input", 1)

    round1_vars = vm.get_round_variables(1)
    assert len(round1_vars) == 2
    assert "input_mask_1_r1" in round1_vars
    assert "output_mask_1_r1" in round1_vars

    round2_vars = vm.get_round_variables(2)
    assert len(round2_vars) == 1
    assert "input_mask_1_r2" in round2_vars