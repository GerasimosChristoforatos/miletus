"""The CPU level the paper's numbers are bit-identical on (decision D18).

numpy chooses its SIMD kernels at run time from the CPU's instruction set. With AVX-512 (numpy's X86_V4 level:
AVX512F, CD, VL, BW, DQ) it sums float arrays in a different order than with AVX2, so the last binary digit of some
results depends on the CPU (at most 3.3e-14 relative over the 56 published runs; no published number changes).
The paper's numbers were computed on an AVX-512 CPU, and Miletus reproduces them bit for bit only there.
"""
import platform

import numpy as np

REFERENCE_FEATURES = ('AVX512F', 'AVX512CD', 'AVX512VL', 'AVX512BW', 'AVX512DQ')


def _features():
    try:
        from numpy._core._multiarray_umath import __cpu_features__ as f
    except ImportError:              # numpy < 2
        from numpy.core._multiarray_umath import __cpu_features__ as f
    return f


def cpu_model():
    try:
        with open('/proc/cpuinfo') as fh:
            for line in fh:
                if line.startswith('model name'):
                    return line.split(':', 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def reference_capable():
    """True if numpy runs its AVX-512 kernels here, the level the paper's numbers were computed at."""
    f = _features()
    if platform.machine() not in ('x86_64', 'AMD64'):
        return False
    if 'X86_V4' in f:                # numpy >= 2.4: the dispatch level (False also when disabled for numpy)
        return bool(f['X86_V4'])
    return all(f.get(k, False) for k in REFERENCE_FEATURES)


def report():
    f = _features()
    on = [k for k in REFERENCE_FEATURES if f.get(k, False)]
    return (f"CPU: {cpu_model()} | numpy {np.__version__} AVX-512 in CPU: {', '.join(on) or 'none'}; "
            f"numpy X86_V4 kernels: {'on' if f.get('X86_V4', bool(on)) else 'off'} | "
            f"paper reference level (D18): {'yes' if reference_capable() else 'NO: exact paper locks will differ in the last digit'}")
