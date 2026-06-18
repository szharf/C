#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试 JSON 解析逻辑（Markdown 代码块处理）
"""

import sys
import io

# 设置 UTF-8 编码输出（Windows 兼容）
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

import json
import re

# 测试用例：包含 Markdown 代码块的 JSON
test_response = '''```json
{
    "result": "根据提供的实体和地点信息进行初步筛查，未发现与当前主要制裁名单（OFAC、EU、UN）的明确匹配。",
    "confidence": 95,
    "verified": false,
    "cited_rules": ["OFAC SDN List Screening Guidelines"],
    "details": {
        "blocked": false,
        "hit_details": [],
        "recommendation": "建议进行完整尽职调查",
        "requires_escalation": false
    }
}
```'''

print("=" * 60)
print("测试 JSON 解析（Markdown 代码块处理）")
print("=" * 60)

# 原始内容
print("\n原始内容:")
print(test_response[:100] + "...")

# 尝试直接解析（会失败）
print("\n1. 尝试直接解析 JSON:")
try:
    result = json.loads(test_response)
    print(f"   ✅ 成功: {list(result.keys())}")
except json.JSONDecodeError as e:
    print(f"   ❌ 失败: {e}")

# 使用正则表达式提取代码块中的 JSON
print("\n2. 使用正则表达式提取 Markdown 代码块:")
json_pattern = r'```(?:json)?\s*\n?(.*?)\n?```'
json_match = re.search(json_pattern, test_response, re.DOTALL)
if json_match:
    clean_content = json_match.group(1).strip()
    print(f"   提取的内容 (前 100 字符): {clean_content[:100]}...")
    try:
        result = json.loads(clean_content)
        print(f"   ✅ 解析成功!")
        print(f"   结果键列表: {list(result.keys())}")
        print(f"   confidence: {result.get('confidence')}")
        print(f"   details.blocked: {result.get('details', {}).get('blocked')}")
    except json.JSONDecodeError as e:
        print(f"   ❌ 解析失败: {e}")
else:
    print("   ❌ 未找到代码块")

# 测试其他格式
test_cases = [
    ('纯 JSON', '{"key": "value"}'),
    ('带换行的 JSON', '{\n  "key": "value"\n}'),
    ('无语言标记的代码块', '```\n{"key": "value"}\n```'),
    ('JS 语言的代码块', '```js\n{"key": "value"}\n```'),
]

print("\n3. 测试其他格式:")
for name, content in test_cases:
    print(f"\n   测试: {name}")
    json_match = re.search(json_pattern, content, re.DOTALL)
    if json_match:
        clean_content = json_match.group(1).strip()
    else:
        clean_content = content.strip()
    try:
        result = json.loads(clean_content)
        print(f"      ✅ 成功: {result}")
    except json.JSONDecodeError as e:
        print(f"      ❌ 失败: {e}")

print("\n" + "=" * 60)
print("测试完成")
print("=" * 60)
