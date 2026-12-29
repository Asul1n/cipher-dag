"""测试会话级状态目录：避免测试读写真实的 backend/logs/jobs 与结果库。"""
import os
import tempfile

os.environ.setdefault("CRYPT_JOBS_DIR", tempfile.mkdtemp(prefix="crypto-jobs-test-"))
os.environ.setdefault(
    "CRYPT_RESULTS_DB",
    os.path.join(tempfile.mkdtemp(prefix="crypto-results-test-"), "results.db"),
)
