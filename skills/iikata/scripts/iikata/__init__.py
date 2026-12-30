"""日本語のビジネス文の、言葉遣いの誤りとモデルの日本語の崩れを見つける。"""
from .engine import Finding, check, load_rules
from .meaning import compare

__version__ = "0.3.0"
__all__ = ["Finding", "check", "compare", "load_rules", "__version__"]
