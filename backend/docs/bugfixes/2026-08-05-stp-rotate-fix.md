# STP Rotate Operator and Hex Constant Fix

## Problem

STP solver was crashing with two different errors:

1. **Rotate operator crash**:
```
stp: /home/asuka/stp/stp/lib/STPManager/STPManager.cpp:317:
stp::ASTNode stp::STPMgr::CreateZeroConst(unsigned int):
Assertion `width > 0' failed.
```

2. **CVC syntax error**:
```
CVC syntax error: line 115
syntax error
```

## Root Causes

### Issue 1: Invalid Rotate Shift Amounts

The rotate operator handlers in both `stp_linear/linear.py` and `stp_diff/linear.py`
were generating invalid shift operations when the shift amount was 0:

```python
# Before fix:
if direction == 'left':
    constraint = f"ASSERT({dst} = {src_var} << {shift_amount} | {src_var} >> {width - shift_amount});"
```

When `shift_amount = 0` and `width = 32`, this generated:
```
ASSERT(dst = src << 0 | src >> 32);
```

STP requires shift amounts to be in the range `[0, width-1]` for a bitvector.
Shifting by `width` (32 in this case) causes STP to attempt creating a 0-width
bitvector constant, triggering the assertion failure.

### Issue 2: Invalid Hex Constant Format

The non-zero constraint in `stp_linear_analyzer.py` used incorrect hex format:

```python
# Before fix:
non_zero_expr = " OR ".join([f"{v} != 0hex0" for v in input_vars])
```

This generated:
```cvc
ASSERT(input1_r1 != 0hex0 OR input2_r1 != 0hex0 ...);
```

In CVC, hex constants must specify the full bit width. For a 32-bit value,
`0hex0` is invalid; it must be `0hex00000000` (8 hex digits for 32 bits).

## Solutions

### Fix 1: Handle Rotate Edge Cases

Added a modulo operation and special case handling for shift amounts:

```python
# After fix:
shift_amount = shift_amount % width

if shift_amount == 0:
    # Rotate by 0 or full width is a no-op
    constraint = f"ASSERT({dst} = {src_var});"
elif direction == 'left':
    constraint = f"ASSERT({dst} = {src_var} << {shift_amount} | {src_var} >> {width - shift_amount});"
else:
    constraint = f"ASSERT({dst} = {src_var} >> {shift_amount} | {src_var} << {width - shift_amount});"
```

### Fix 2: Use Correct Hex Constant Format

Updated to use full 32-bit hex representation:

```python
# After fix:
non_zero_expr = " OR ".join([f"{v} != 0hex00000000" for v in input_vars])
```

Now generates:
```cvc
ASSERT(input1_r1 != 0hex00000000 OR input2_r1 != 0hex00000000 ...);
```

## Files Modified

1. [backend/app/services/operators/stp/stp_linear/linear.py](backend/app/services/operators/stp/stp_linear/linear.py) -
   Fixed `handle_stp_linear_rotate` function (lines 10-42)

2. [backend/app/services/operators/stp/stp_diff/linear.py](backend/app/services/operators/stp/stp_diff/linear.py) -
   Fixed `handle_rotate` function (lines 35-62)

3. [backend/app/services/analyzers/stp_linear_analyzer.py](backend/app/services/analyzers/stp_linear_analyzer.py) -
   Fixed hex constant format in non-zero constraint (line 333)

## Tests Added

Created [backend/tests/test_stp_rotate_fix.py](backend/tests/test_stp_rotate_fix.py) with comprehensive tests:
- Rotate by 0 generates simple assignment
- Rotate by full width is treated as rotate by 0
- Normal rotate operations work correctly
- Large shift amounts are properly handled with modulo
- Integration test verifies no invalid shifts in generated CVC
- Hex constant format uses correct bit width

All tests pass successfully.

## Examples

### Rotate Fix

Before:
```cvc
ASSERT(v_rotate_node_r1 = v_modadd_node_r1 << 0 | v_modadd_node_r1 >> 32);
```

After:
```cvc
ASSERT(v_rotate_node_r1 = v_modadd_node_r1);
```

### Hex Constant Fix

Before:
```cvc
ASSERT(input1_r1 != 0hex0 OR input2_r1 != 0hex0 ...);
```

After:
```cvc
ASSERT(input1_r1 != 0hex00000000 OR input2_r1 != 0hex00000000 ...);
```

Both fixes prevent STP crashes and generate correct CVC syntax.