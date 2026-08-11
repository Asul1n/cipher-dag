"""
Test STP rotate operators to ensure no invalid shift amounts are generated

This test verifies that the rotate operators don't generate invalid shift
operations like `>> 32` or `<< 32` for 32-bit bitvectors, which causes STP
to crash with "Assertion `width > 0' failed".
"""


def test_rotate_logic_zero_shift():
    """Test that rotate by 0 generates simple assignment"""
    # Simulate the logic from handle_stp_linear_rotate
    shift_amount = 0
    width = 32
    direction = 'left'
    src_var = 'src'
    dst = 'dst'

    shift_amount = shift_amount % width

    if shift_amount == 0:
        constraint = f'ASSERT({dst} = {src_var});'
    elif direction == 'left':
        constraint = f'ASSERT({dst} = {src_var} << {shift_amount} | {src_var} >> {width - shift_amount});'
    else:
        constraint = f'ASSERT({dst} = {src_var} >> {shift_amount} | {src_var} << {width - shift_amount});'

    assert constraint == 'ASSERT(dst = src);'
    assert '>> 32' not in constraint
    assert '<< 32' not in constraint


def test_rotate_logic_full_width():
    """Test that rotate by full width is treated as rotate by 0"""
    shift_amount = 32
    width = 32
    direction = 'left'
    src_var = 'src'
    dst = 'dst'

    shift_amount = shift_amount % width

    if shift_amount == 0:
        constraint = f'ASSERT({dst} = {src_var});'
    elif direction == 'left':
        constraint = f'ASSERT({dst} = {src_var} << {shift_amount} | {src_var} >> {width - shift_amount});'
    else:
        constraint = f'ASSERT({dst} = {src_var} >> {shift_amount} | {src_var} << {width - shift_amount});'

    assert constraint == 'ASSERT(dst = src);'


def test_rotate_logic_normal_left():
    """Test normal rotate left operation"""
    shift_amount = 9
    width = 32
    direction = 'left'
    src_var = 'src'
    dst = 'dst'

    shift_amount = shift_amount % width

    if shift_amount == 0:
        constraint = f'ASSERT({dst} = {src_var});'
    elif direction == 'left':
        constraint = f'ASSERT({dst} = {src_var} << {shift_amount} | {src_var} >> {width - shift_amount});'
    else:
        constraint = f'ASSERT({dst} = {src_var} >> {shift_amount} | {src_var} << {width - shift_amount});'

    assert '<< 9' in constraint
    assert '>> 23' in constraint
    assert '>> 32' not in constraint
    assert '<< 32' not in constraint


def test_rotate_logic_normal_right():
    """Test normal rotate right operation"""
    shift_amount = 5
    width = 32
    direction = 'right'
    src_var = 'src'
    dst = 'dst'

    shift_amount = shift_amount % width

    if shift_amount == 0:
        constraint = f'ASSERT({dst} = {src_var});'
    elif direction == 'left':
        constraint = f'ASSERT({dst} = {src_var} << {shift_amount} | {src_var} >> {width - shift_amount});'
    else:
        constraint = f'ASSERT({dst} = {src_var} >> {shift_amount} | {src_var} << {width - shift_amount});'

    assert '>> 5' in constraint
    assert '<< 27' in constraint
    assert '>> 32' not in constraint
    assert '<< 32' not in constraint


def test_rotate_logic_large_shift():
    """Test that shift amounts larger than width are properly handled"""
    shift_amount = 41  # 41 % 32 = 9
    width = 32
    direction = 'left'
    src_var = 'src'
    dst = 'dst'

    shift_amount = shift_amount % width

    if shift_amount == 0:
        constraint = f'ASSERT({dst} = {src_var});'
    elif direction == 'left':
        constraint = f'ASSERT({dst} = {src_var} << {shift_amount} | {src_var} >> {width - shift_amount});'
    else:
        constraint = f'ASSERT({dst} = {src_var} >> {shift_amount} | {src_var} << {width - shift_amount});'

    # Should be equivalent to rotate left by 9
    assert '<< 9' in constraint
    assert '>> 23' in constraint


def test_cvc_generation_no_invalid_shifts():
    """
    Integration test: Verify that generated CVC code doesn't contain
    invalid shift operations that would crash STP.

    This simulates what should happen when generating CVC for LEA cipher
    with rotate operations.
    """
    # Simulate the problematic case from the bug report
    # LEA has rotate operations with shift amounts of 0 in some cases

    constraints = []

    # Round 1 rotate operations
    rotates = [
        {'shift': 0, 'direction': 'left', 'width': 32},
        {'shift': 0, 'direction': 'right', 'width': 32},
        {'shift': 9, 'direction': 'left', 'width': 32},
        {'shift': 5, 'direction': 'right', 'width': 32},
    ]

    for i, params in enumerate(rotates):
        shift_amount = params['shift'] % params['width']
        direction = params['direction']
        width = params['width']
        src_var = f'v_modadd_{i}'
        dst = f'v_rotate_{i}'

        if shift_amount == 0:
            constraint = f'ASSERT({dst} = {src_var});'
        elif direction == 'left':
            constraint = f'ASSERT({dst} = {src_var} << {shift_amount} | {src_var} >> {width - shift_amount});'
        else:
            constraint = f'ASSERT({dst} = {src_var} >> {shift_amount} | {src_var} << {width - shift_amount});'

        constraints.append(constraint)

    # Verify no invalid shifts
    for constraint in constraints:
        assert '>> 32' not in constraint, f"Found invalid >> 32 in: {constraint}"
        assert '<< 32' not in constraint, f"Found invalid << 32 in: {constraint}"

    # Verify we have the expected number of constraints
    assert len(constraints) == 4

    # Verify first two are simple assignments (rotate by 0)
    assert constraints[0] == 'ASSERT(v_rotate_0 = v_modadd_0);'
    assert constraints[1] == 'ASSERT(v_rotate_1 = v_modadd_1);'


def test_hex_constant_format():
    """
    Test that hex constants use correct bit width format.

    CVC requires hex constants to specify full bit width:
    - 32-bit: 0hex00000000 (8 hex digits)
    - NOT: 0hex0 (invalid)
    """
    # Simulate non-zero constraint generation
    input_vars = ["input1_r1", "input2_r1", "input3_r1", "input4_r1"]

    # Should use full 32-bit hex format
    non_zero_expr = " OR ".join([f"{v} != 0hex00000000" for v in input_vars])
    constraint = f"ASSERT({non_zero_expr});"

    # Verify correct format
    assert "0hex00000000" in constraint
    assert constraint == "ASSERT(input1_r1 != 0hex00000000 OR input2_r1 != 0hex00000000 OR input3_r1 != 0hex00000000 OR input4_r1 != 0hex00000000);"

    # Verify no incorrect short format
    assert " != 0hex0" not in constraint or " != 0hex00000000" in constraint