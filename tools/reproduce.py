import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from tools.calendar_check import run as calendar_run
from tools.check import check
from tools.sources import ROOT
from tools.study import run


def main():
    from threadpoolctl import threadpool_limits

    with tempfile.TemporaryDirectory() as tmp, threadpool_limits(limits=1):
        folder = Path(tmp)
        run(folder)
        calendar_run(folder)
        check(folder)
        for name in [
            "observed",
            "coverage",
            "calendar",
            "calendar-simulation",
            "example",
        ]:
            a = pd.read_csv(ROOT / "results" / (name + ".csv"))
            b = pd.read_csv(folder / (name + ".csv"))
            assert list(a) == list(b) and len(a) == len(b)
            for k in a:
                if pd.api.types.is_numeric_dtype(a[k]):
                    np.testing.assert_allclose(a[k], b[k], rtol=1e-8, atol=1e-8)
                else:
                    assert a[k].equals(b[k]), (name, k)
    print("Reproduced all observed comparisons and known-truth experiments.")


if __name__ == "__main__":
    main()
