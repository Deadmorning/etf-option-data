# V4 版本更新计划 - GitHub 同步

**基准版本**: GitHub `option_collector_v4.py` (Deadmorning/etf-option-data)  
**更新日期**: 2026-03-30  
**目标**: 在 GitHub V4 基础上整合新功能

---

## 一、保留的 GitHub V4 原有功能 ✅

这些功能**不要改动**，已经很好：

| 功能 | 说明 | 状态 |
|------|------|------|
| 新浪 API 限流 | 60-70 秒随机延迟 | ✅ 保留 |
| 开盘/收盘降频 | 9:30-10:00、14:30-15:00 → 2 分钟/次 | ✅ 保留 |
| 连续失败退避 | 指数退避，最多 5 分钟 | ✅ 保留 |
| ETF 价格备用 | 新浪 → AKShare | ✅ 保留 |
| 合约信息缓存 | 内存 + 文件 + Tushare | ✅ 保留 |
| VeighNa 集成 | TickData/BarData 转换 | ✅ 保留 |
| JSON 文件存储 | data/latest.json + 详细数据 | ✅ 保留 |

---

## 二、需要新增的功能 🆕

### 1. 午休时间跳过采集 ⏸️

**新增方法**:
```python
def _is_trading_time(self) -> bool:
    """判断是否在交易时间内"""
    
def _get_current_period(self) -> str:
    """获取当前时间段类型"""
    
def should_skip_collection(self) -> tuple[bool, str]:
    """判断是否应该跳过本次采集"""
```

**时段划分**:
| 时段 | 行为 | 频率 |
|------|------|------|
| 9:30-10:00 | ✅ 采集 | 2 分钟/次（防爬） |
| 10:00-11:30 | ✅ 采集 | 1 分钟/次 |
| 11:30-13:00 | ⏸️ **跳过** | 不采集 |
| 13:00-14:30 | ✅ 采集 | 1 分钟/次 |
| 14:30-15:00 | ✅ 采集 | 2 分钟/次（防爬） |
| 其他 | ⏸️ 跳过 | 不采集 |

**主循环修改**:
```python
while True:
    # 新增：检查是否应该跳过
    should_skip, skip_reason = collector.should_skip_collection()
    if should_skip:
        logger.info(f"⏸️ 跳过采集 - {skip_reason}")
        time_module.sleep(60)
        continue
    
    # 原有采集逻辑...
```

---

### 2. Black-76 理论定价备用 🧮

**修改方法**: `get_option_realtime_price()`

**原有逻辑**:
```python
def get_option_realtime_price(self, ts_code: str) -> Optional[Dict]:
    return self.sina.get_option_price(ts_code)  # 仅新浪
```

**新逻辑**:
```python
def get_option_realtime_price(self, ts_code: str) -> Optional[Dict]:
    # 1. 优先使用新浪
    price_data = self.sina.get_option_price(ts_code)
    if price_data:
        return price_data
    
    # 2. 新浪失败，使用 Black-76 模型估算
    # - 获取实时 ETF 价格
    # - 使用缓存的 IV
    # - 计算理论价格
    theoretical_price = self.pricer.black_price(flag, F, K, t, sigma)
    return {
        'last_price': theoretical_price,
        'source': 'black76_theoretical',
        ...
    }
```

---

### 3. IV 缓存机制 📦

**新增属性**:
```python
def __init__(self, ts_token: str):
    # ... 原有属性 ...
    self.iv_cache = {}  # 缓存各合约的隐含波动率
```

**新增方法**:
```python
def update_iv_cache(self, ts_code: str, iv: float):
    """更新合约的隐含波动率缓存"""
    if iv and iv > 0:
        self.iv_cache[ts_code] = iv
```

**修改 `estimate_option_price()`**:
```python
# 成功后更新 IV 缓存
if market_price and market_price > 0:
    sigma = self.pricer.implied_volatility(market_price, F, K, t, flag)
    if not np.isnan(sigma):
        self.update_iv_cache(ts_code, sigma)  # 新增
```

**使用缓存**:
```python
# 新浪失败时
sigma = self.iv_cache.get(ts_code, 0.35)  # 优先用缓存
```

---

### 4. 修复时间模块冲突 🔧

**原有导入**:
```python
from datetime import datetime, timedelta
import time
```

**新导入**:
```python
from datetime import datetime, timedelta, time
import time as time_module
```

**替换所有**:
```python
time.sleep(...) → time_module.sleep(...)
```

---

## 三、修改文件列表

| 文件 | 修改类型 | 说明 |
|------|----------|------|
| `option_collector_v4.py` | 修改 | 整合所有新功能 |
| `V4_CHANGELOG.md` | 新增 | 更新日志 |

---

## 四、Git 提交计划

```bash
# 1. 检查当前状态
git status
git pull origin main

# 2. 备份当前版本
cp option_collector_v4.py option_collector_v4.py.backup

# 3. 应用更新（手动编辑或使用 patch）

# 4. 测试
python3 option_collector_v4.py  # 运行测试

# 5. 提交
git add option_collector_v4.py
git commit -m "feat(v4): 新增午休跳过、理论定价备用、IV 缓存机制

- 新增 _is_trading_time() 判断交易时间
- 新增 _get_current_period() 划分 5 个时段
- 新增 should_skip_collection() 午休/盘后跳过采集
- 增强 get_option_realtime_price() 支持 Black-76 理论定价备用
- 新增 iv_cache 机制缓存隐含波动率
- 新增 update_iv_cache() 方法
- 修复 time 模块导入冲突
- 保留原有新浪限流防爬策略（9:30-10:00、14:30-15:00 为 2 分钟/次）

BREAKING CHANGE: 午休时间（11:30-13:00）不再采集数据"

# 6. 推送
git push origin main

# 7. 打标签
git tag v4.1.0
git push origin v4.1.0
```

---

## 五、测试清单

### 单元测试
- [ ] 时段判断逻辑测试
- [ ] 午休跳过逻辑测试
- [ ] IV 缓存更新/读取测试
- [ ] Black-76 理论定价测试

### 集成测试
- [ ] 9:30-10:00 采集（2 分钟/次）
- [ ] 10:00-11:30 采集（1 分钟/次）
- [ ] 11:30-13:00 跳过
- [ ] 13:00-14:30 采集（1 分钟/次）
- [ ] 14:30-15:00 采集（2 分钟/次）

### 备用方案测试
- [ ] 新浪正常 → 使用市场价格
- [ ] 新浪失败 → 使用理论定价
- [ ] IV 缓存为空 → 使用默认 35%
- [ ] IV 缓存有值 → 使用缓存值

---

## 六、版本规划

| 版本 | 日期 | 内容 |
|------|------|------|
| v4.0.0 | 2026-03-29 | GitHub 原始版本 |
| **v4.1.0** | **2026-03-30** | **午休跳过 + 理论定价 + IV 缓存** |
| v4.2.0 | 待定 | WebSocket 实时推送（规划） |
| v4.3.0 | 待定 | IV 曲面插值（规划） |

---

**状态**: 📝 准备更新  
**下一步**: 应用补丁到 `option_collector_v4.py`
