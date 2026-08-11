"""
Test DLCT router independently of the full application.
This script verifies that the DLCT router can be imported and used correctly.
"""

import sys
import os

# Add the backend/app directory to Python path
app_dir = os.path.join(os.path.dirname(__file__), 'app')
sys.path.insert(0, app_dir)

print("Testing DLCT router...")

try:
    # Test import
    from api.dlct_router import router, analyze_dlct, get_dlct_methods, _convert_result_to_response
    print("✅ Successfully imported DLCT router module")

    # Test router configuration
    assert router.prefix == "/analyze", f"Prefix mismatch: {router.prefix}"
    print(f"✅ Router prefix correct: {router.prefix}")

    assert "DLCT Analysis" in router.tags, f"Tags mismatch: {router.tags}"
    print(f"✅ Router tags correct: {router.tags}")

    # Test routes
    routes = [route.path for route in router.routes]
    expected_routes = ['/analyze/dlct', '/analyze/dlct/methods']
    for expected in expected_routes:
        assert expected in routes, f"Missing route: {expected}"
    print(f"✅ All expected routes present: {routes}")

    # Test schemas
    from schemas.dlct_schema import (
        DLCTAnalysisRequest,
        DLCTAnalysisResponse,
        DLCTValuePair,
        DLCTComputationMethod,
        DLCTAnalysisScope
    )
    print("✅ Successfully imported DLCT schemas")

    # Test request model
    request = DLCTAnalysisRequest(
        basicParams={
            "algorithmName": "TestCipher",
            "roundNum": 1,
            "blockSize": 16,
            "branchNum": 4
        },
        roundFunction={
            "nodes": [{"id": "x0", "type": "input"}],
            "edges": []
        }
    )
    print(f"✅ DLCTAnalysisRequest created successfully")

    # Test analyzer
    from services.dlct.dlct_analyzer import DLCTAnalyzer
    analyzer = DLCTAnalyzer()
    methods = analyzer.get_supported_methods()
    print(f"✅ DLCTAnalyzer initialized, supported methods: {methods}")

    # Test exceptions
    from services.dlct.exceptions import (
        DLCTError,
        DLCTValidationError,
        DLCTComputationError,
        DLCTTimeoutError,
        DLCTResourceError
    )
    print("✅ Successfully imported DLCT exceptions")

    # Test result conversion
    from services.dlct.base_dlct_computer import DLCTResult
    test_result = DLCTResult(
        success=True,
        probability=0.5,
        weight=1,
        metadata={
            "algorithmName": "Test",
            "roundNum": 1,
            "method": "walsh",
            "high_bias_pairs": [
                {
                    "delta": 1,
                    "lambda_mask": 2,
                    "dlct_value": 0.25,
                    "normalized_bias": 0.125
                }
            ]
        }
    )

    response = _convert_result_to_response(
        result=test_result,
        task_id="test-123",
        computation_method="auto",
        analysis_scope="round",
        execution_time=0.5,
        bias_threshold=0.1
    )

    print(f"✅ Result conversion successful")
    print(f"   - Task ID: {response.taskId}")
    print(f"   - Status: {response.status}")
    print(f"   - Method: {response.computationMethod}")
    print(f"   - High bias pairs: {len(response.highBiasPairs)}")

    print("\n🎉 All DLCT router tests passed!")

except Exception as e:
    print(f"\n❌ Test failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)