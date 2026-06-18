#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智谱AI OCR 测试脚本
测试 ZhipuAI GLM-4V 图像识别功能
"""

import asyncio
import sys
import base64
from pathlib import Path

# Set UTF-8 encoding for Windows
if sys.platform == "win32":
    import io
    sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding='utf-8')
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')


def print_separator(title: str = ""):
    """Print visual separator"""
    print("\n" + "=" * 60)
    if title:
        print(f"  {title}")
        print("=" * 60)


async def test_config():
    """测试配置是否正确加载"""
    print_separator("1. 测试配置加载")

    from app.config import settings

    print(f"📌 OCR_PROVIDER: {settings.ocr_provider}")
    print(f"📌 ZHIPU_API_KEY: {'已配置' if settings.zhipu_api_key else '未配置'}")

    if settings.zhipu_api_key:
        # 只显示前8位和后4位
        key = settings.zhipu_api_key
        masked = f"{key[:8]}...{key[-4:]}" if len(key) > 12 else "***"
        print(f"📌 API Key: {masked}")
        return True
    else:
        print("❌ ZHIPU_API_KEY 未配置")
        return False


async def test_zhipu_connection():
    """测试智谱AI连接"""
    print_separator("2. 测试智谱AI连接")

    from app.config import settings

    if not settings.zhipu_api_key:
        print("❌ 跳过：API Key 未配置")
        return False

    try:
        from zhipuai import ZhipuAI

        client = ZhipuAI(api_key=settings.zhipu_api_key)
        print(f"✅ ZhipuAI 客户端创建成功")

        # 测试简单对话
        print("\n📤 发送测试请求...")
        response = client.chat.completions.create(
            model="glm-4-flash",  # 使用免费的 flash 模型
            messages=[
                {"role": "user", "content": "你好，请回复'连接成功'"}
            ],
            temperature=0.1,
        )

        result = response.choices[0].message.content
        print(f"📥 响应: {result}")
        print("✅ 智谱AI 连接成功！")
        return True

    except ImportError:
        print("❌ zhipuai 包未安装")
        print("   请运行: pip install zhipuai")
        return False
    except Exception as e:
        print(f"❌ 连接失败: {e}")
        return False


async def test_ocr_with_text_image():
    """使用简单的文本图片测试OCR"""
    print_separator("3. 测试 OCR 功能")

    from app.config import settings

    if not settings.zhipu_api_key:
        print("❌ 跳过：API Key 未配置")
        return False

    try:
        from zhipuai import ZhipuAI

        client = ZhipuAI(api_key=settings.zhipu_api_key)

        # 创建一个简单的测试图片（纯文本的base64编码）
        # 这里使用一个1x1像素的透明图片作为示例，实际使用时需要替换为真实图片
        print("📌 注意：需要提供真实图片进行测试")
        print("📌 测试方式：")
        print("   1. 将测试图片放到 test_data/ 目录")
        print("   2. 运行: python test_ocr.py")

        # 尝试查找测试图片
        test_images = []
        test_dir = Path("test_data")
        if test_dir.exists():
            for ext in [".png", ".jpg", ".jpeg"]:
                test_images.extend(test_dir.glob(f"*{ext}"))

        if test_images:
            test_file = test_images[0]
            print(f"\n📄 找到测试图片: {test_file}")

            with open(test_file, "rb") as f:
                image_data = base64.b64encode(f.read()).decode("utf-8")

            print("📤 正在调用 GLM-4V 进行 OCR...")
            response = client.chat.completions.create(
                model="glm-4v-flash",  # 多模态模型
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:image/jpeg;base64,{image_data}"}
                            },
                            {
                                "type": "text",
                                "text": "请提取图片中的所有文本内容。只返回提取的文本，不要添加任何解释。"
                            }
                        ]
                    }
                ],
                temperature=0.1,
            )

            text = response.choices[0].message.content

            print(f"\n📥 OCR 结果:")
            print("-" * 40)
            print(text)
            print("-" * 40)
            print(f"📊 文本长度: {len(text)} 字符")
            print("✅ OCR 测试成功！")
            return True
        else:
            print("\n💡 提示：请在 test_data/ 目录中放置测试图片")
            print("   支持格式: .png, .jpg, .jpeg")
            return False

    except Exception as e:
        print(f"❌ OCR 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_ocr_provider():
    """测试 OCR Provider 封装"""
    print_separator("4. 测试 OCR Provider")

    from app.utils.ocr_providers.zhipuai import ZhipuAIProvider
    from app.config import settings

    provider = ZhipuAIProvider(api_key=settings.zhipu_api_key)

    print(f"📌 Provider: {provider.provider_name}")
    print(f"📌 Mock 模式: {provider.is_mock_mode}")

    if provider.is_mock_mode:
        print("❌ Provider 处于 Mock 模式，请检查配置")
        return False

    # 查找测试图片
    test_dir = Path("test_data")
    test_images = []
    if test_dir.exists():
        for ext in [".png", ".jpg", ".jpeg"]:
            test_images.extend(test_dir.glob(f"*{ext}"))

    if test_images:
        test_file = str(test_images[0])
        print(f"\n📄 测试文件: {test_file}")

        result = await provider.extract_text(test_file)

        print(f"\n📥 提取结果:")
        print("-" * 40)
        print(result.text[:300] + "..." if len(result.text) > 300 else result.text)
        print("-" * 40)
        print(f"📊 置信度: {result.confidence:.1f}%")
        print(f"📊 Provider: {result.provider}")
        print(f"📊 元数据: {result.metadata}")
        print("✅ OCR Provider 测试成功！")
        return True
    else:
        print("💡 未找到测试图片，跳过")
        return False


async def main():
    """主测试流程"""
    print_separator("智谱AI OCR 测试")
    print("📋 测试步骤:")
    print("   1. 配置加载")
    print("   2. API 连接")
    print("   3. OCR 功能")
    print("   4. Provider 封装")

    results = []

    # 测试配置
    config_ok = await test_config()
    results.append(("配置加载", config_ok))

    if not config_ok:
        print("\n❌ 请先配置 ZHIPU_API_KEY")
        return

    # 测试连接
    conn_ok = await test_zhipu_connection()
    results.append(("API 连接", conn_ok))

    # 测试OCR
    ocr_ok = await test_ocr_with_text_image()
    results.append(("OCR 功能", ocr_ok))

    # 测试Provider
    provider_ok = await test_ocr_provider()
    results.append(("Provider 封装", provider_ok))

    # 总结
    print_separator("测试总结")
    for name, ok in results:
        status = "✅ 通过" if ok else "❌ 失败"
        print(f"  {status}  {name}")

    all_ok = all(ok for _, ok in results)
    print_separator()
    if all_ok:
        print("🎉 所有测试通过！智谱AI OCR 配置正确！")
    else:
        print("⚠️ 部分测试失败，请检查配置")


if __name__ == "__main__":
    asyncio.run(main())
