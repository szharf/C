# 测试模式配置说明

## 概述

为了方便测试，系统新增了 `test_mode` 配置开关，可以在测试模式下使用更宽松的阈值，避免过于敏感地触发 fallback。

## 配置位置

**文件**: `app/config.py`

## 配置项

### 主开关
```python
test_mode: bool = True  # True=宽松模式，False=严格模式
```

### 阈值配置 (测试模式 / 严格模式)

| 配置项 | 测试模式 | 严格模式 | 说明 |
|--------|---------|---------|------|
| `ocr_confidence_threshold_hard` | (30, 60) | (30, 60) | OCR置信度低于此值触发hard fallback |
| `sanction_match_threshold_hard` | (99, 95) | (99, 95) | 制裁匹配高于此值触发hard fallback |
| `ocr_confidence_threshold_soft` | (40, 60) | (40, 60) | OCR置信度在此范围触发soft fallback |
| `similarity_threshold_soft_low` | (70, 85) | (70, 85) | 相似度下限 |
| `similarity_threshold_soft_high` | (99, 99) | (99, 99) | 相似度上限 |
| `confidence_threshold_soft_low` | (40, 60) | (40, 60) | 置信度下限 |
| `confidence_threshold_soft_high` | (99, 95) | (99, 95) | 置信度上限 |

## 触发条件对比

### Hard Fallback (硬熔断)

| 条件 | 测试模式 | 严格模式 |
|------|---------|---------|
| OCR置信度过低 | < 30% | < 60% |
| 制裁匹配过高 | ≥ 99% | ≥ 95% |
| 致命软条款 | ✅ | ✅ |

### Soft Fallback (软降级/待人工确认)

| 条件 | 测试模式 | 严格模式 |
|------|---------|---------|
| 相似度中等 | 70% - 99% | 85% - 99% |
| 置信度中等 | 40% - 99% | 60% - 95% |

### 红绿灯颜色

| 颜色 | 测试模式 | 严格模式 |
|------|---------|---------|
| 🟢 Green | ≥ 99% | ≥ 95% |
| 🟡 Yellow | 40% - 99% | 60% - 95% |
| 🔴 Red | < 40% | < 60% |

## 使用方法

### 方法 1: 修改 config.py (推荐)

```python
# app/config.py
class Settings(BaseSettings):
    # ...
    test_mode: bool = False  # 设置为 False 启用严格模式
```

### 方法 2: 通过环境变量

```bash
# Linux/Mac
export TEST_MODE=false

# Windows
set TEST_MODE=false

# 或在 .env 文件中
TEST_MODE=false
```

## 测试建议

### 开发调试阶段
```python
test_mode: bool = True  # 使用宽松阈值
```

### 生产环境
```python
test_mode: bool = False  # 使用严格阈值
```

### 完全关闭 fallback (仅用于演示)

如果想要完全关闭 fallback 测试工作流，可以将所有阈值设置得更宽松：

```python
# 测试模式 - 超宽松配置
ocr_confidence_threshold_hard: tuple = (0, 0)      # 永不触发hard fallback
sanction_match_threshold_hard: tuple = (100, 100)  # 永不触发hard fallback
similarity_threshold_soft_low: tuple = (0, 0)       # 永不触发soft fallback
confidence_threshold_soft_low: tuple = (0, 0)       # 永不触发soft fallback
```

## 验证配置

运行测试后，查看日志中的阈值应用情况：

```bash
python test_c01_workflow.py -d test_data/C01
```

日志会显示使用的模式和阈值。
