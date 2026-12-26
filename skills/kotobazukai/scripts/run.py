"""インストールせずに動かす入口。python3 run.py check 文.txt"""
import sys

if sys.version_info < (3, 11):
    print("kotobazukai: Python 3.11 以上で動かしてください", file=sys.stderr)
    sys.exit(2)

from kotobazukai.cli import main

sys.exit(main())
