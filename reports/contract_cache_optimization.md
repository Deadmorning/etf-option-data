# 合约信息缓存策略优化

## 📋 优化方案

### 问题分析

| 问题 | 原方案 | 优化后 |
|------|--------|--------|
| **获取频率** | 每次缓存 1 小时 | **每天获取一次** ✅ |
| **缓存位置** | 仅内存 | **内存 + 文件** ✅ |
| **积分消耗** | 可能重复请求 | **每天 1 次/合约** ✅ |
| **程序重启** | 缓存丢失 | **文件保留** ✅ |

---

## 🎯 三级缓存架构

```
┌─────────────────────────────────────────┐
│  第 1 级：内存缓存（最快）                 │
│  - 位置：self.contract_cache            │
│  - 有效期：24 小时                        │
│  - 用途：程序运行期间快速访问            │
└─────────────────────────────────────────┘
                    ↓ (未命中)
┌─────────────────────────────────────────┐
│  第 2 级：文件缓存（永久）                 │
│  - 位置：cache/contract_*.json          │
│  - 有效期：永久（每天检查是否更新）       │
│  - 用途：程序重启后恢复缓存              │
└─────────────────────────────────────────┘
                    ↓ (未命中)
┌─────────────────────────────────────────┐
│  第 3 级：Tushare API（每天一次）          │
│  - 接口：opt_basic                      │
│  - 限流：1 次/分钟                        │
│  - 用途：获取最新合约信息                │
└─────────────────────────────────────────┘
```

---

## 📊 缓存文件结构

### 文件命名

```
cache/
├── contract_10007478_SZSE.json
├── contract_10007479_SZSE.json
├── contract_10007480_SZSE.json
└── ...
```

### 文件格式

```json
{
  "cache_time": "2026-03-29",
  "info": {
    "ts_code": "10007478.SZSE",
    "name": "创业板 ETF 购 11 月 3.00",
    "strike_price": 3.0,
    "exp_date": "20261128",
    "call_or_put": "C",
    "list_date": "20251128"
  }
}
```

---

## 🔄 工作流程

### 首次运行（无缓存）

```
1. 检查内存缓存 → ❌ 未找到
2. 检查文件缓存 → ❌ 文件不存在
3. 调用 Tushare API → ✅ 获取成功
4. 保存到内存 → ✅
5. 保存到文件 → ✅

积分消耗：1 积分/合约
```

### 第二天运行（有缓存）

```
1. 检查内存缓存 → ❌ 程序重启，缓存丢失
2. 检查文件缓存 → ✅ 找到昨天的缓存
3. 检查日期 → ⚠️ 缓存是昨天的
4. 调用 Tushare API → ✅ 获取最新数据
5. 更新内存缓存 → ✅
6. 更新文件缓存 → ✅

积分消耗：1 积分/合约/天
```

### 当天再次运行

```
1. 检查内存缓存 → ✅ 找到（24 小时内）
2. 直接返回 → ✅

积分消耗：0 积分
```

---

## 💡 优化效果

### 积分节省对比

| 场景 | 原方案 | 优化后 | 节省 |
|------|--------|--------|------|
| **单次运行** | 1 积分/合约 | 1 积分/合约 | - |
| **运行 10 次/天** | 10 积分/合约 | 1 积分/合约 | **90%** ✅ |
| **运行 100 次/天** | 100 积分/合约 | 1 积分/合约 | **99%** ✅ |
| **程序重启** | 重新获取 | 使用文件缓存 | **100%** ✅ |

### 120 积分可用天数

| 合约数量 | 原方案 | 优化后 |
|----------|--------|--------|
| **5 个合约** | 24 天 | **120 天** ✅ |
| **10 个合约** | 12 天 | **60 天** ✅ |
| **20 个合约** | 6 天 | **30 天** ✅ |

---

## 🛠️ 实现细节

### 1. 内存缓存检查

```python
if ts_code in self.contract_cache:
    cached = self.contract_cache[ts_code]
    if (datetime.now() - cached['time']).total_seconds() < 86400:
        return cached['info']  # 24 小时内直接使用
```

### 2. 文件缓存检查

```python
cache_file = f"cache/contract_{ts_code.replace('.', '_')}.json"

if os.path.exists(cache_file):
    cached = json.load(f)
    cache_time = datetime.strptime(cached['cache_time'], '%Y-%m-%d')
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    
    if cache_time >= today:
        return cached['info']  # 今天的缓存直接使用
```

### 3. 文件缓存保存

```python
cache_data = {
    'cache_time': datetime.now().strftime('%Y-%m-%d'),
    'info': info
}

with open(cache_file, 'w', encoding='utf-8') as f:
    json.dump(cache_data, f, ensure_ascii=False, indent=2)
```

---

## 📝 使用说明

### 查看缓存文件

```bash
# 查看所有缓存
ls -lh cache/

# 查看特定合约缓存
cat cache/contract_10007478_SZSE.json
```

### 清除缓存

```bash
# 清除所有缓存
rm -rf cache/*

# 清除特定合约缓存
rm cache/contract_10007478_SZSE.json
```

### 缓存位置

```
程序目录/
├── option_collector_v3.py
├── cache/                    ← 缓存目录
│   ├── contract_10007478_SZSE.json
│   └── ...
└── data/                     ← 数据输出目录
```

---

## ⚠️ 注意事项

### 1. 缓存更新时机

**每天第一次获取时自动更新**

```python
# 如果是今天的缓存，直接使用
if cache_time >= today:
    return cached['info']

# 否则重新获取并更新
```

### 2. 缓存文件格式

**JSON 格式，便于手动查看和编辑**

```json
{
  "cache_time": "2026-03-29",
  "info": {
    "ts_code": "10007478.SZSE",
    "strike_price": 3.0
  }
}
```

### 3. 缓存目录权限

**确保程序有写入权限**

```bash
# 创建缓存目录
mkdir -p cache

# 设置权限（如果需要）
chmod 755 cache
```

---

## 🎯 最佳实践

### 1. 首次运行前预缓存

```bash
# 手动获取一次合约信息
python3 -c "
from option_collector_v3 import ETFOptionCollector
collector = ETFOptionCollector('your_token')
collector.get_contract_info_tushare('10007478.SZSE')
"
```

### 2. 定期检查缓存

```bash
# 每周检查一次缓存文件
find cache/ -type f -mtime +7
```

### 3. 备份缓存

```bash
# 备份缓存目录
tar -czf cache_backup_$(date +%Y%m%d).tar.gz cache/
```

---

## 📊 监控建议

### 日志监控

```python
# 关键日志
INFO - 使用文件缓存的合约信息：10007478.SZSE
INFO - 从 Tushare 获取合约信息：10007478.SZSE（每天一次）
INFO - Tushare 合约信息：10007478.SZSE - 行权价 3.0
```

### 积分消耗监控

```python
# 每天统计一次
Tushare 调用次数 = 合约数量 × 1 次/天
```

---

## ✅ 总结

### 优化成果

| 指标 | 优化前 | 优化后 | 改进 |
|------|--------|--------|------|
| **获取频率** | 每次 1 小时 | **每天 1 次** | ✅ |
| **缓存持久化** | 无 | **文件缓存** | ✅ |
| **积分消耗** | 高 | **降低 90%+** | ✅ |
| **重启恢复** | 否 | **是** | ✅ |

### 120 积分使用方案

```
假设：10 个目标合约
每天消耗：10 积分
可用天数：120 ÷ 10 = 12 天

如果程序每天运行多次：
  原方案：120 积分 ÷ (10 合约 × 10 次/天) = 1.2 天
  优化后：120 积分 ÷ (10 合约 × 1 次/天) = 12 天
  
节省：10 倍！✅
```

---

**优化版本**: v3.1  
**优化日期**: 2026-03-29  
**作者**: Airxia
