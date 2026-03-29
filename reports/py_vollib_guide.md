# py_vollib 期权定价库使用指南

## 📊 测试结果总结

### ✅ 可用功能

| 功能 | 状态 | 说明 |
|------|------|------|
| **Black-Scholes 定价** | ✅ | 计算看涨/看跌期权理论价格 |
| **希腊字母计算** | ✅ | Delta, Gamma, Theta, Vega, Rho |
| **隐含波动率** | ⚠️ | 需使用 scipy 自行实现 |

---

## 🎯 核心功能测试

### 1. 期权定价

```python
from py_vollib.black_scholes import black_scholes

# 参数
S = 3.293      # 标的价格（ETF 实时价）
K = 3.300      # 行权价
t = 30/365.0   # 到期时间（30 天）
r = 0.025      # 无风险利率
sigma = 0.35   # 波动率（假设 35%）

# 计算价格
call_price = black_scholes('c', S, K, t, r, sigma)
put_price = black_scholes('p', S, K, t, r, sigma)

print(f"Call: {call_price:.4f} 元")  # 0.1317 元
print(f"Put:  {put_price:.4f} 元")   # 0.1319 元
```

---

### 2. 希腊字母计算

```python
from py_vollib.black_scholes.greeks.analytical import delta, gamma, theta, vega, rho

# 看涨期权希腊字母
call_delta = delta('c', S, K, t, r, sigma)  # 0.5197
call_gamma = gamma('c', S, K, t, r, sigma)  # 1.2059
call_theta = theta('c', S, K, t, r, sigma)  # -0.0023
call_vega = vega('c', S, K, t, r, sigma)    # 0.0038
call_rho = rho('c', S, K, t, r, sigma)      # 0.0013

# 看跌期权希腊字母
put_delta = delta('p', S, K, t, r, sigma)   # -0.4803
```

---

### 3. 隐含波动率（需 scipy）

```python
from scipy.optimize import brentq
from py_vollib.black_scholes import black_scholes

def implied_volatility(market_price, S, K, t, r, option_type):
    """计算隐含波动率"""
    def objective(sigma):
        return black_scholes(option_type, S, K, t, r, sigma) - market_price
    
    # 波动率范围 0.01 - 5.0
    return brentq(objective, 0.01, 5.0)

# 使用示例
market_price = 0.135  # 市场价格
iv = implied_volatility(market_price, S, K, t, r, 'c')
print(f"隐含波动率：{iv*100:.2f}%")  # 约 36%
```

---

## 📈 参数敏感性分析

### 不同波动率对价格的影响

| 波动率 | Call 价格 | Put 价格 |
|--------|----------|---------|
| 20% | 0.0752 元 | 0.0754 元 |
| 25% | 0.0940 元 | 0.0943 元 |
| 30% | 0.1128 元 | 0.1131 元 |
| **35%** | **0.1317 元** | **0.1319 元** |
| 40% | 0.1505 元 | 0.1507 元 |
| 45% | 0.1693 元 | 0.1695 元 |
| 50% | 0.1880 元 | 0.1883 元 |

**结论**: 波动率每增加 5%，期权价格约增加 0.018-0.019 元

---

### 不同到期时间的影响

| 天数 | Call 价格 | Put 价格 |
|------|----------|---------|
| 7 天 | 0.0610 元 | 0.0665 元 |
| 14 天 | 0.0882 元 | 0.0920 元 |
| **30 天** | **0.1317 元** | **0.1319 元** |
| 60 天 | 0.1894 元 | 0.1828 元 |
| 90 天 | 0.2343 元 | 0.2210 元 |
| 180 天 | 0.3374 元 | 0.3040 元 |

**结论**: 时间价值与 sqrt(时间) 成正比

---

### 不同行权价的影响（虚实度）

| 行权价 | 虚实度 | Call 价格 | Put 价格 |
|--------|--------|----------|---------|
| 3.00 | 实值 8.9% | 0.3280 元 | 0.0289 元 |
| 3.10 | 实值 5.9% | 0.2514 元 | 0.0520 元 |
| 3.20 | 实值 2.8% | 0.1856 元 | 0.0860 元 |
| **3.30** | **平值** | **0.1317 元** | **0.1319 元** |
| 3.40 | 虚值 3.2% | 0.0897 元 | 0.1897 元 |
| 3.50 | 虚值 6.3% | 0.0586 元 | 0.2584 元 |
| 3.60 | 虚值 9.3% | 0.0367 元 | 0.3363 元 |

**结论**: 
- 实值 Call 价格高，Put 价格低
- 虚值 Call 价格低，Put 价格高
- 平值附近价格最合理

---

## 💡 实际应用场景

### 场景 1: 使用 ETF 实时价格估算期权价格

```python
import akshare as ak
from py_vollib.black_scholes import black_scholes

# 1. 获取 ETF 实时价格
df = ak.fund_etf_spot_em()
etf_price = df[df['代码'] == '159915'].iloc[0]['最新价']

# 2. 从 Tushare 获取合约信息
# K = 行权价
# t = (到期日 - 今日) / 365

# 3. 假设波动率（可用历史波动率或行业平均）
sigma = 0.35  # 35%

# 4. 计算理论价格
call_price = black_scholes('c', etf_price, K, t, r, sigma)
```

**优点**: 
- ✅ 使用 ETF 实时价格
- ✅ 计算快速
- ✅ 120 积分足够

**缺点**:
- ⚠️ 波动率需假设
- ⚠️ 与真实价格有偏差

---

### 场景 2: 使用 Tushare 昨收价估算波动率

```python
import tushare as ts
from scipy.optimize import brentq

# 1. 获取期权昨收价
df = pro.opt_daily(ts_code='10007478.SZSE', start_date='20260328')
market_price = df.iloc[0]['close']

# 2. 获取 ETF 价格
etf_price = 3.293

# 3. 反推隐含波动率
def implied_volatility(market_price, S, K, t, r, option_type):
    def objective(sigma):
        return black_scholes(option_type, S, K, t, r, sigma) - market_price
    return brentq(objective, 0.01, 5.0)

iv = implied_volatility(market_price, etf_price, K, t, r, 'c')

# 4. 用 IV 计算实时价格
real_time_price = black_scholes('c', real_time_etf_price, K, t, r, iv)
```

**优点**:
- ✅ 使用真实市场价格
- ✅ 波动率更准确
- ✅ 可用于实时估算

**缺点**:
- ⚠️ 依赖 T+1 数据
- ⚠️ 计算稍复杂

---

### 场景 3: 计算希腊字母用于风控

```python
from py_vollib.black_scholes.greeks.analytical import delta, gamma, theta, vega

# 计算持仓的希腊值
position_delta = delta('c', S, K, t, r, sigma) * position_size
position_gamma = gamma('c', S, K, t, r, sigma) * position_size
position_theta = theta('c', S, K, t, r, sigma) * position_size
position_vega = vega('c', S, K, t, r, sigma) * position_size

print(f"Delta 风险：{position_delta}")  # 方向性风险
print(f"Gamma 风险：{position_gamma}")  # Delta 变化速度
print(f"Theta 衰减：{position_theta}")  # 每日时间损失
print(f"Vega 风险：{position_vega}")    # 波动率风险
```

---

## 🔧 集成到数据采集程序

### 修改后的架构

```python
# option_data_collector_v3.py

import akshare as ak
import tushare as ts
from py_vollib.black_scholes import black_scholes
from py_vollib.black_scholes.greeks.analytical import delta, gamma, theta, vega, rho
from scipy.optimize import brentq

class OptionPriceEstimator:
    """期权价格估算器"""
    
    def __init__(self, risk_free_rate=0.025):
        self.r = risk_free_rate
    
    def get_etf_price(self):
        """获取 ETF 实时价格"""
        df = ak.fund_etf_spot_em()
        return df[df['代码'] == '159915'].iloc[0]['最新价']
    
    def estimate_option_price(self, ts_code, etf_price, sigma=0.35):
        """估算期权价格"""
        # 从合约代码解析行权价和到期日
        K, expiry_date = self.parse_contract_info(ts_code)
        
        # 计算到期时间
        t = (expiry_date - datetime.now()).days / 365.0
        
        # 判断期权类型
        option_type = 'c' if 'C' in ts_code else 'p'
        
        # 计算理论价格
        price = black_scholes(option_type, etf_price, K, t, self.r, sigma)
        
        # 计算希腊字母
        greeks = {
            'delta': delta(option_type, etf_price, K, t, self.r, sigma),
            'gamma': gamma(etf_price, K, t, self.r, sigma),
            'theta': theta(option_type, etf_price, K, t, self.r, sigma),
            'vega': vega(etf_price, K, t, self.r, sigma),
            'rho': rho(option_type, etf_price, K, t, self.r, sigma),
        }
        
        return {
            'price': price,
            'greeks': greeks,
            'sigma': sigma,
        }
    
    def calibrate_sigma(self, ts_code, market_price, etf_price):
        """校准波动率（使用市场价格反推）"""
        K, expiry_date = self.parse_contract_info(ts_code)
        t = (expiry_date - datetime.now()).days / 365.0
        option_type = 'c' if 'C' in ts_code else 'p'
        
        def objective(sigma):
            return black_scholes(option_type, etf_price, K, t, self.r, sigma) - market_price
        
        iv = brentq(objective, 0.01, 5.0)
        return iv
```

---

## ⚠️ 注意事项

### 1. 波动率假设

```python
# 创业板 ETF 典型波动率范围
sigma_range = {
    '低波动': 0.20,   # 20%
    '正常': 0.30,     # 30%
    '高波动': 0.40,   # 40%
    '极端': 0.50+,    # 50%+
}

# 建议：使用历史波动率或 Tushare 昨收价反推
```

### 2. 参数准确性

| 参数 | 来源 | 准确性 |
|------|------|--------|
| **S (标的价格)** | AKShare 实时 | ✅ 高 |
| **K (行权价)** | Tushare 合约信息 | ✅ 高 |
| **t (到期时间)** | Tushare 合约信息 | ✅ 高 |
| **r (无风险利率)** | 假设（2.5%） | ⚠️ 中 |
| **sigma (波动率)** | 假设或反推 | ⚠️ 中 |

### 3. 与真实价格的偏差

```
理论价格 vs 真实价格:
  - 平值期权：偏差 < 5%
  - 实值期权：偏差 < 10%
  - 虚值期权：偏差可能 > 20%
  
原因:
  - 波动率假设不准确
  - 市场供需影响
  - 流动性差异
```

---

## 📝 总结

### py_vollib 能力评估

| 功能 | 评分 | 说明 |
|------|------|------|
| **定价准确性** | ⭐⭐⭐⭐ | BS 模型标准实现 |
| **希腊值计算** | ⭐⭐⭐⭐⭐ | 完整准确 |
| **隐含波动率** | ⭐⭐⭐ | 需自行实现 |
| **计算速度** | ⭐⭐⭐⭐⭐ | 非常快 |
| **文档质量** | ⭐⭐⭐⭐ | 较完善 |

### 推荐使用场景

✅ **适合**:
- 盘后回测（使用 T+1 数据）
- 实时价格估算（使用 ETF 实时价）
- 希腊值计算（风控）
- 波动率分析

❌ **不适合**:
- 高频交易（需真实期权行情）
- 精确套利（需真实买卖盘口）

### 最佳实践

1. **使用 ETF 实时价格** + **Tushare 合约信息**
2. **波动率校准**: 用 Tushare 昨收价反推 IV
3. **实时更新**: 每分钟重新计算
4. **本地缓存**: 避免重复计算

---

**文档版本**: v1.0  
**测试日期**: 2026-03-29  
**py_vollib 版本**: 最新版
