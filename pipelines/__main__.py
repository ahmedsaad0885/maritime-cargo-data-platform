"""Allow ``python -m pipelines`` to print a short help line."""

from pipelines.datasets.__main__ import main

if __name__ == "__main__":
    raise SystemExit(main())
