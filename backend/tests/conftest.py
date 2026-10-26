"""测试会话级作业状态目录：避免测试读写真实的 backend/logs/jobs。"""
import os
import tempfile

os.environ.setdefault("CRYPT_JOBS_DIR", tempfile.mkdtemp(prefix="crypto-jobs-test-"))
