#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试 JSON 正则提取
"""

import sys
import io
import json
import re

# 设置 UTF-8 编码输出
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# This is the exact content from the log
content = '''```json
{
    "result": "根据提供的实体和地点信息进行初步筛查，未发现与当前主要制裁名单（OFAC、EU、UN）的明确匹配。",
    "confidence": 95,
    "verified": false,
    "cited_rules": ["OFAC SDN List Screening Guidelines", "EU Consolidated Sanctions List", "UN Security Council Consolidated List"],
    "details": {
        "blocked": false,
        "hit_details": [],
        "recommendation": "本次筛查结果为CLEAR（未发现制裁风险）。建议：1. 完成交易对手的完整尽职调查，包括最终受益人所有权（UBO）核查。2. 确认货物描述不涉及军民两用物项或受控商品。3. 本次筛查基于提供的有限信息，不排除在更广泛筛查（如船名、银行、关联方）中发现风险的可能。",
        "requires_escalation": false
    }
}
```'''

print("=" * 60)
print("测试正则表达式提取 JSON")
print("=" * 60)

# Test with the exact pattern from deepseek_client.py
json_pattern = r'```(?:json)?\s*\n?(.*?)\n?```'
print(f"\n正则表达式: {json_pattern}")

json_match = re.search(json_pattern, content, re.DOTALL)
if json_match:
    clean_content = json_match.group(1).strip()
    print(f"\n✅ 正则匹配成功!")
    print(f"   提取的内容长度: {len(clean_content)} 字符")
    print(f"   前100字符: {clean_content[:100]}")

    # Try parsing
    try:
        result = json.loads(clean_content)
        print(f"\n✅ JSON 解析成功!")
        print(f"   结果键列表: {list(result.keys())}")
        print(f"   confidence: {result.get('confidence')}")
        print(f"   details.blocked: {result.get('details', {}).get('blocked')}")
    except json.JSONDecodeError as e:
        print(f"\n❌ JSON 解析失败: {e}")
        print(f"   clean_content repr: {repr(clean_content[:200])}")
        # Check for hidden characters
        print(f"\n   检查隐藏字符:")
        for i, char in enumerate(clean_content[:50]):
            if char == '\n':
                print(f"     [{i}] = \\\\n (newline)")
            elif char == '\r':
                print(f"     [{i}] = \\\\r (carriage return)")
            elif char == '\t':
                print(f"     [{i}] = \\\\t (tab)")
            elif ord(char) < 32:
                print(f"     [{i}] = {ord(char)} (control char)")
else:
    print("\n❌ 正则匹配失败!")
    print(f"   尝试查找内容中的反引号...")
    backtick_positions = [i for i, c in enumerate(content) if c == '`']
    if backtick_positions:
        print(f"   找到反引号位置: {backtick_positions[:10]}")
        for pos in backtick_positions[:6]:
            print(f"     位置 {pos}: ...{content[max(0,pos-5):pos+10]}...")

print("\n" + "=" * 60)
