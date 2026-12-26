"""インストールせずに動かす入口。python3 run.py check 文.txt"""
import sys
from pathlib import Path

if sys.version_info < (3, 11):
    print("kotobazukai: Python 3.11 以上で動かしてください", file=sys.stderr)
    sys.exit(2)

# python3 -I では、この台本の置き場が探す所に入らないので、自分で足す
sys.path.insert(0, str(Path(__file__).resolve().parent))

from kotobazukai.cli import main

sys.exit(main())
