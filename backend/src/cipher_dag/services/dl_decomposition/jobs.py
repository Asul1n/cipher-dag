# backend/app/services/dl_decomposition/jobs.py
"""兼容层：作业表已泛化到 services.job_registry，旧导入路径保持可用。"""
from cipher_dag.services.job_registry import (  # noqa: F401
    BusyError,
    get,
    reset,
    start,
)
