# BankAgent Engine - OCR Providers Module
#
# v1.1.0 起默认仅启用 ZhipuAI（云端 OCR），PaddleOCR 已不再默认打包进镜像。
# 如需启用 PaddleOCR：
#   1. pip install paddleocr paddlepaddle
#   2. 将 paddleocr.py.bak 重命名回 paddleocr.py
#   3. 取消下方 PaddleOCRProvider 相关导入与 __all__ 注释
#   4. 设置环境变量 OCR_PROVIDER=paddleocr

from .base import OCRProvider, OCRResult
from .zhipuai import ZhipuAIProvider
# from .paddleocr import PaddleOCRProvider   # 可选启用（需先 pip install）

__all__ = [
    "OCRProvider",
    "OCRResult",
    "ZhipuAIProvider",
    # "PaddleOCRProvider",  # 可选启用
]