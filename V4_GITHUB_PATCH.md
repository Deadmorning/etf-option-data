# V4.1.0 更新补丁说明

**基准版本**: GitHub V4.0 (Deadmorning/etf-option-data/main)  
**目标版本**: V4.1.0  
**更新日期**: 2026-03-30

---

## 快速应用补丁

### 方案 1：直接复制本地文件到 GitHub 仓库

```bash
# 1. 克隆/更新仓库
cd /path/to/etf-option-data
git pull origin main

# 2. 备份原文件
cp option_collector_v4.py option_collector_v4.py.v4.0.backup

# 3. 复制本地更新后的文件
cp /Users/oc/.jvs/.openclaw/workspace/etf_option_data/option_collector_v4.py ./

# 4. 测试
python3 option_collector_v4.py

# 5. 提交
git add option_collector_v4.py
git commit -m "feat(v4.1): 新增午休跳过、理论定价备用、IV 缓存

新功能:
- 新增 _is_trading_time() 判断交易时间
- 新增 _get_current_period() 划分 5 个时段
- 新增 should_skip_collection() 午休/盘后跳过采集
- 增强 get_option_realtime_price() 支持 Black-76 理论定价备用
- 新增 iv_cache 机制缓存隐含波动率
- 新增 update_iv_cache() 方法

修复:
- 修复 time 模块导入冲突 (import time as time_module)

保留:
- 新浪限流防爬策略（9:30-10:00、14:30-15:00 为 2 分钟/次）
- ETF 价格备用方案（新浪 → AKShare）
- 合约信息缓存（新浪 → 缓存 → Tushare）
- VeighNa 数据格式转换

BREAKING CHANGE: 午休时间（11:30-13:00）不再采集数据"

# 6. 推送
git push origin main

# 7. 打标签
git tag v4.1.0
git push origin v4.1.0
```

---

### 方案 2：手动应用补丁（逐段修改）

如果不想直接覆盖，可以手动应用以下补丁：

#### 补丁 1：修复时间模块导入（第 23-24 行）

```diff
- from datetime import datetime, timedelta
- import time
+ from datetime import datetime, timedelta, time
+ import time as time_module
```

#### 补丁 2：新增时段判断方法（SinaOptionAPI 类中，_rate_limit 方法之前）

```python
def _is_trading_time(self) -> bool:
    """
    判断是否在交易时间内
    
    Returns:
        True: 交易时间，False: 非交易时间（午休/盘后）
    """
    now = datetime.now().time()
    
    # 上午交易时段 9:30-11:30
    if time(9, 30) <= now <= time(11, 30):
        return True
    # 下午交易时段 13:00-15:00
    if time(13, 0) <= now <= time(15, 0):
        return True
    
    return False

def _get_current_period(self) -> str:
    """
    获取当前时间段类型
    
    Returns:
        时间段类型：'trading_am' | 'lunch_break' | 'trading_pm' | 'pre_market' | 'after_market'
    """
    now = datetime.now().time()
    
    if time(9, 30) <= now <= time(11, 30):
        return 'trading_am'    # 上午交易
    elif time(11, 30) < now < time(13, 0):
        return 'lunch_break'   # 午休
    elif time(13, 0) <= now <= time(15, 0):
        return 'trading_pm'    # 下午交易
    elif now < time(9, 30):
        return 'pre_market'    # 盘前
    else:
        return 'after_market'  # 盘后

def should_skip_collection(self) -> tuple[bool, str]:
    """
    判断是否应该跳过本次采集
    
    Returns:
        (skip, reason): 是否跳过 + 原因
    """
    period = self._get_current_period()
    
    if period == 'lunch_break':
        return True, "午休时间（11:30-13:00）"
    elif period == 'pre_market':
        return True, "盘前时间（未到 9:30）"
    elif period == 'after_market':
        return True, "盘后时间（已过 15:00）"
    
    return False, "交易时间"
```

#### 补丁 3：修改限流方法（_rate_limit，替换原有的 _rate_limit）

```python
def _rate_limit(self):
    """限流控制（时间段感知 + 随机延迟）"""
    now = datetime.now()
    current_time = now.time()
    
    # 获取当前时段
    period = self._get_current_period()
    
    if self.last_call:
        elapsed = (now - self.last_call).total_seconds()
        
        # 根据时段设置采集频率
        if period == 'lunch_break':
            # 午休时段：不采集，等待到 13:00
            min_interval = 999999.0  # 极大值，实际由主循环判断跳过
            logger.info(f"⏸️ 午休时间（11:30-13:00），暂停采集")
        elif period == 'pre_market':
            # 盘前：等待到 9:30
            min_interval = 600.0 + np.random.uniform(0, 60)
            logger.info(f"🌅 盘前时间，降低采集频率至 10 分钟/次")
        elif period == 'after_market':
            # 盘后：等待到次日 9:30
            min_interval = 600.0 + np.random.uniform(0, 60)
            logger.info(f"🌙 盘后时间，降低采集频率至 10 分钟/次")
        elif time(9, 30) <= current_time <= time(10, 0):
            # 开盘高风险时段：2 分钟 + 随机 0-20 秒（防爬）
            min_interval = 120.0 + np.random.uniform(0, 20)
            logger.debug("当前为开盘高风险时段，降低频率")
        elif time(14, 30) <= current_time <= time(15, 0):
            # 收盘高风险时段：2 分钟 + 随机 0-20 秒（防爬）
            min_interval = 120.0 + np.random.uniform(0, 20)
            logger.debug("当前为收盘高风险时段，降低频率")
        else:
            # 正常交易时段：1 分钟 + 随机 0-10 秒
            min_interval = 60.0 + np.random.uniform(0, 10)
        
        if elapsed < min_interval:
            wait_time = min_interval - elapsed
            logger.debug(f"限流等待{wait_time:.1f}秒（时段：{period}）")
            time_module.sleep(wait_time)
    
    # 连续失败后的退避
    if self.consecutive_fails > 0:
        extra_wait = min(self.base_wait * self.consecutive_fails, self.max_wait)
        logger.warning(f"连续失败{self.consecutive_fails}次，额外等待{extra_wait:.0f}秒")
        time_module.sleep(extra_wait)
    
    self.last_call = now
```

#### 补丁 4：新增 IV 缓存属性（ETFOptionCollector.__init__，缓存部分）

```python
# 缓存
self.etf_price_cache = None
self.contract_cache = {}
self.option_chain_cache = None
self.last_etf_update = None
self.iv_cache = {}  # 缓存各合约的隐含波动率 ← 新增
```

#### 补丁 5：新增 IV 缓存方法（ETFOptionCollector 类中）

```python
def update_iv_cache(self, ts_code: str, iv: float):
    """
    更新合约的隐含波动率缓存
    
    Args:
        ts_code: 合约代码
        iv: 隐含波动率
    """
    if iv and iv > 0:
        self.iv_cache[ts_code] = iv
        logger.debug(f"更新 IV 缓存：{ts_code} IV={iv*100:.1f}%")
```

#### 补丁 6：修改期权价格方法（get_option_realtime_price，完全替换）

```python
def get_option_realtime_price(self, ts_code: str) -> Optional[Dict]:
    """
    获取期权实时价格（新浪优先，理论定价备用）
    
    数据源优先级:
    1. 新浪财经（实时，秒级更新）
    2. Black-76 模型理论定价（基于实时 ETF 价格估算）
    
    Args:
        ts_code: 合约代码（如：10007478.SZSE）
        
    Returns:
        实时价格数据
    """
    # 1. 优先使用新浪
    logger.debug(f"尝试从新浪获取期权价格：{ts_code}")
    price_data = self.sina.get_option_price(ts_code)
    
    if price_data:
        logger.debug(f"新浪获取成功：{ts_code} = {price_data.get('last_price', 0):.4f} 元")
        return price_data
    
    # 2. 新浪失败，使用 Black-76 模型估算理论价格
    logger.warning(f"新浪获取失败，使用 Black-76 模型估算：{ts_code}")
    
    try:
        # 获取合约信息
        contract_info = self.contract_cache.get(ts_code, {}).get('info', {})
        if not contract_info:
            logger.error(f"未找到合约信息：{ts_code}")
            return None
        
        # 获取实时 ETF 价格
        etf_price = self.get_etf_price()
        if etf_price is None:
            logger.error("无法获取 ETF 价格，无法估算期权价格")
            return None
        
        # 提取合约参数
        K = contract_info.get('strike_price', 0)
        exp_date = contract_info.get('exp_date', '')
        call_or_put = contract_info.get('call_or_put', '')
        
        # 计算到期时间
        try:
            expiry_date = datetime.strptime(exp_date, '%Y%m%d')
            t = max((expiry_date - datetime.now()).days / 365.0, 0.001)
        except:
            logger.error(f"到期日解析失败：{exp_date}")
            return None
        
        # 确定波动率（使用缓存的 IV 或默认值）
        sigma = self.iv_cache.get(ts_code, 0.35)  # 默认 35%
        
        # Black-76 模型计算理论价格
        F = etf_price
        flag = 'c' if call_or_put == 'C' else 'p'
        theoretical_price = self.pricer.black_price(flag, F, K, t, sigma)
        
        # 计算 Greeks
        greeks = self.pricer.calculate_greeks(flag, F, K, t, sigma)
        
        # 构建价格数据（理论价格）
        price_data = {
            'ts_code': ts_code,
            'bid_price': theoretical_price * 0.95,  # 估算买一价
            'ask_price': theoretical_price * 1.05,  # 估算卖一价
            'last_price': theoretical_price,
            'volume': 0,  # 无法估算
            'open_interest': 0,  # 无法估算
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'source': 'black76_theoretical',
            'etf_price': etf_price,
            'sigma': sigma,
            'greeks': greeks
        }
        
        logger.info(
            f"理论定价成功：{ts_code} 理论价={theoretical_price:.4f} 元 "
            f"(ETF={etf_price:.3f}, IV={sigma*100:.1f}%, Δ={greeks['delta']:.3f})"
        )
        return price_data
        
    except Exception as e:
        logger.error(f"理论定价失败：{e}")
        import traceback
        traceback.print_exc()
        return None
```

#### 补丁 7：修改定价方法（estimate_option_price，波动率部分）

```python
# 5. 确定波动率
if market_price and market_price > 0:
    # 从市场价格反推 IV
    sigma = self.pricer.implied_volatility(market_price, F, K, t, flag)
    if not np.isnan(sigma):
        logger.info(f"从市场价反推 IV: {sigma*100:.2f}%")
        # 更新 IV 缓存 ← 新增
        self.update_iv_cache(ts_code, sigma)
    else:
        sigma = 0.35
else:
    # 使用默认波动率或缓存的 IV ← 修改
    sigma = self.iv_cache.get(ts_code, 0.35)
```

#### 补丁 8：修改主循环（main 函数，while 循环开始部分）

```python
try:
    while True:
        iteration += 1
        current_time_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        # 检查是否应该跳过采集 ← 新增
        should_skip, skip_reason = collector.should_skip_collection()
        if should_skip:
            logger.info(f"⏸️ 跳过采集 - {skip_reason} [{current_time_str}]")
            # 等待 1 分钟后再次检查
            time_module.sleep(60)
            continue
        
        logger.info(f"\n{'='*60}")
        logger.info(f"第{iteration}次采集 - {current_time_str}")
        logger.info(f"{'='*60}")
        
        # 原有逻辑继续...
```

#### 补丁 9：替换所有 time.sleep 为 time_module.sleep

```bash
# 使用 sed 批量替换
sed -i '' 's/time\.sleep/time_module.sleep/g' option_collector_v4.py
```

---

## 验证清单

应用补丁后，运行以下测试：

```bash
# 1. 语法检查
python3 -m py_compile option_collector_v4.py

# 2. 导入测试
python3 -c "import option_collector_v4; print('OK')"

# 3. 时段判断测试
python3 -c "
from option_collector_v4 import SinaOptionAPI
api = SinaOptionAPI()
print(f'当前时段：{api._get_current_period()}')
print(f'是否交易时间：{api._is_trading_time()}')
"

# 4. 运行测试（非交易时间）
python3 option_collector_v4.py
# 应该显示：⏸️ 跳过采集 - 午休时间/盘后时间
```

---

## 回滚方案

如果更新后有问题，可以快速回滚：

```bash
# 回滚到 V4.0
git checkout option_collector_v4.py.v4.0.backup option_collector_v4.py

# 或者
cp option_collector_v4.py.v4.0.backup option_collector_v4.py
```

---

**推荐方案**: 方案 1（直接复制本地文件）  
**风险**: 低（已有备份）  
**预计时间**: 5 分钟
