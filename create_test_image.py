#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
创建 OCR 测试图片
使用 PIL 创建包含中英文文本的测试图片
"""

import sys
from pathlib import Path

# Set UTF-8 encoding for Windows
if sys.platform == "win32":
    import io
    sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding='utf-8')
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')


def create_test_invoice_image():
    """创建测试发票图片"""
    try:
        from PIL import Image, ImageDraw, ImageFont

        # 创建白色背景图片
        width, height = 600, 400
        image = Image.new('RGB', (width, height), color='white')
        draw = ImageDraw.Draw(image)

        # 尝试使用中文字体，如果失败则使用默认字体
        try:
            # Windows 中文字体
            font_large = ImageFont.truetype("msyh.ttc", 24)
            font_normal = ImageFont.truetype("msyh.ttc", 18)
        except:
            try:
                # Linux/Mac 中文字体
                font_large = ImageFont.truetype("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc", 24)
                font_normal = ImageFont.truetype("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc", 18)
            except:
                # 默认字体（可能不支持中文）
                font_large = ImageFont.load_default()
                font_normal = ImageFont.load_default()

        # 绘制文本
        y = 30
        texts = [
            ("商业发票", font_large),
            ("", font_normal),
            ("发票号码: INV-2026-001", font_normal),
            ("发票日期: 2026-03-12", font_normal),
            ("", font_normal),
            ("受益人: ABC Trading Co. Ltd", font_normal),
            ("申请人: XYZ Bank Ltd", font_normal),
            ("", font_normal),
            ("金额: USD 50,000.00", font_normal),
            ("货物描述: Computer components", font_normal),
            ("数量: 1000 units", font_normal),
        ]

        for text, font in texts:
            draw.text((50, y), text, fill='black', font=font)
            y += 30

        # 确保目录存在
        output_dir = Path("test_data")
        output_dir.mkdir(exist_ok=True)

        # 保存图片
        output_path = output_dir / "test_invoice.png"
        image.save(output_path)
        print(f"✅ 测试图片已创建: {output_path}")
        print(f"   尺寸: {width}x{height}")
        print(f"   格式: PNG")

        return output_path

    except ImportError:
        print("❌ PIL/Pillow 未安装")
        print("   请运行: pip install pillow")
        return None
    except Exception as e:
        print(f"❌ 创建图片失败: {e}")
        import traceback
        traceback.print_exc()
        return None


def create_simple_test_image():
    """创建更简单的测试图片（纯英文）"""
    try:
        from PIL import Image, ImageDraw, ImageFont

        # 创建白色背景图片
        width, height = 500, 200
        image = Image.new('RGB', (width, height), color='white')
        draw = ImageDraw.Draw(image)

        # 使用默认字体
        try:
            font = ImageFont.truetype("arial.ttf", 20)
        except:
            font = ImageFont.load_default()

        # 绘制文本
        texts = [
            "COMMERCIAL INVOICE",
            "",
            "Invoice No: INV-2026-001",
            "Date: 2026-03-12",
            "Amount: USD 50,000.00",
        ]

        y = 40
        for text in texts:
            # 计算文本位置使其居中
            bbox = draw.textbbox((0, 0), text, font=font)
            text_width = bbox[2] - bbox[0]
            x = (width - text_width) // 2
            draw.text((x, y), text, fill='black', font=font)
            y += 30

        # 保存图片
        output_dir = Path("test_data")
        output_dir.mkdir(exist_ok=True)
        output_path = output_dir / "test_invoice_en.png"
        image.save(output_path)
        print(f"✅ 英文测试图片已创建: {output_path}")

        return output_path

    except ImportError:
        print("❌ PIL/Pillow 未安装")
        return None
    except Exception as e:
        print(f"❌ 创建图片失败: {e}")
        return None


if __name__ == "__main__":
    print("=" * 60)
    print("创建 OCR 测试图片")
    print("=" * 60)

    # 创建中文测试图片
    path1 = create_test_invoice_image()

    # 创建英文测试图片
    path2 = create_simple_test_image()

    print("\n" + "=" * 60)
    print("✅ 完成！现在可以运行:")
    print("   python test_zhipu_ocr.py")
    print("=" * 60)
