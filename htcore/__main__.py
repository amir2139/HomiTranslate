"""Allow `python -m htcore` as an alias of `python homitranslate.py`."""
import sys

from htcore import cli

if __name__ == "__main__":
    sys.exit(cli.main())
