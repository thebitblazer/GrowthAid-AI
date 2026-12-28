"""Isolated research only. Does not import the clinic."""
import os
for name in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","OMP_NUM_THREADS","LOKY_MAX_CPU_COUNT"):
    os.environ[name] = "2" if name in ("OMP_NUM_THREADS","LOKY_MAX_CPU_COUNT") else "1"
