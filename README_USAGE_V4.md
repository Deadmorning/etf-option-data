# 创业板 ETF 期权数据采集系统 v4.0

## 🎯 核心改进

### 数据源优先级（新浪优先）

| 数据类型 | 优先数据源 | 备用数据源 | 限流 |
|----------|-----------|-----------|------|
| **ETF 实时价格** | 新浪财经 | AKShare | 1 次/分钟 |
| **期权合约信息** | 新浪期权链 | Tushare | 1 次/分钟 |
| **期权实时价格** | 新浪财经 | py_vollib 理论 | 1 次/分钟 |
| **合约基本信息** | 新浪期权链 | Tushare+ 缓存 | 每天 1 次 |

---

## 📊 新浪财经数据能力

### 可获取的数据

| 数据项 | 字段 | 说明 |
|--------|------|------|
| **ETF 价格** | 最新价、涨跌额、涨跌幅 | 实时 |
| **期权合约列表** | 所有认购/认沽合约 | 实时 |
| **合约基本信息** | 合约简称、行权价、到期日 | 静态 |
| **期权实时行情** | 买价、卖价、最新价 | 实时 |
| **成交量** | volume | 实时 |
| **持仓量** | open_interest | 实时 |
| **涨跌幅** | change_percent | 实时 |

---

## 🔄 工作流程

### 开盘首次采集

```
1. 获取期权合约链（新浪）
   ↓ 成功
2. 缓存所有合约信息
   ↓
3. 获取 ETF 实时价格（新浪）
   ↓
4. 获取每个合约的实时价格（新浪）
   ↓
5. 计算隐含波动率和希腊字母
   ↓
6. 保存数据
```

### 盘中采集（每分钟）

```
1. 获取 ETF 实时价格（新浪 > AKShare）
   ↓
2. 获取期权实时价格（新浪）
   ↓
3. 计算理论价格和 Greeks
   ↓
4. 保存数据
```

---

## 📁 文件结构

```
etf_option_data/
├── option_collector_v4.py      ← 主程序（v4.0）
├── option_collector.log        ← 运行日志
├── cache/                       ← 合约信息缓存
│   ├── contract_10007478_SZSE.json
│   └── ...
├── data/                        ← 输出数据
│   ├── option_prices_20260329_093000.json
│   ├── latest.json             ← 最新数据
│   └── ...
└── README_USAGE_V4.md          ← 本文档
```

---

## 🚀 快速开始

### 1. 安装依赖

```bash
pip3 install akshare tushare py_vollib scipy numpy pandas requests
```

### 2. 运行程序

```bash
cd /Users/oc/.jvs/.openclaw/workspace/etf_option_data
python3 option_collector_v4.py
```

### 3. 查看输出

**实时日志**:
```
2026-03-29 09:30:00 - INFO - 新浪获取期权合约链：50 个合约
2026-03-29 09:30:01 - INFO - 新浪 ETF 价格：159915 = 3.293 元
2026-03-29 09:30:02 - INFO - 新浪市场报价：10007478.SZSE = 0.135 元
2026-03-29 09:30:02 - INFO - 从市场价反推 IV: 36.82%
2026-03-29 09:30:02 - INFO - 定价完成：10007478.SZSE 理论价=0.1282 元，市场价=0.135 元
```

**数据文件**:
```json
{
  "etf_price": 3.293,
  "timestamp": "2026-03-29 09:30:02",
  "contracts": [
    {
      "ts_code": "10007478.SZSE",
      "market_price": 0.135,
      "theoretical_price": 0.1282,
      "price_deviation": 5.33,
      "sigma": 0.3682,
      "greeks": {
        "delta": 0.5105,
        "gamma": 1.2044
      }
    }
  ]
}
```

---

## ⚠️ 限流控制

### 新浪财经

- **频率**: 1 次/分钟
- **自动等待**: 程序会自动检测并等待
- **日志**: `新浪限流，等待 XX 秒`

### AKShare（备用）

- **频率**: 1 次/分钟
- **触发条件**: 新浪获取失败时

### Tushare（备用）

- **频率**: 1 次/分钟
- **触发条件**: 新浪和缓存都失败时
- **缓存**: 每天获取一次，永久缓存

---

## 📊 数据输出格式

### 实时数据文件

```json
{
  "etf_price": 3.293,
  "timestamp": "2026-03-29 09:30:02",
  "iteration": 1,
  "contracts": [
    {
      "ts_code": "10007478.SZSE",
      "option_type": "call",
      "strike_price": 3.0,
      "expiry_date": "20261128",
      "sigma": 0.3682,
      "theoretical_price": 0.1282,
      "market_price": 0.135,
      "price_deviation": 5.33,
      "greeks": {
        "delta": 0.5105,
        "gamma": 1.2044,
        "theta": -0.0022,
        "vega": 0.0038,
        "rho": -0.0001
      },
      "moneyness": -0.0932,
      "data_source": "sina"
    }
  ]
}
```

### 字段说明

| 字段 | 说明 | 来源 |
|------|------|------|
| **market_price** | 市场实时价格 | 新浪 |
| **theoretical_price** | BS 理论价格 | py_vollib |
| **price_deviation** | 理论 vs 市场偏差 (%) | 计算 |
| **sigma** | 隐含波动率 | 反推 |
| **greeks** | 希腊字母 | py_vollib |
| **data_source** | 数据来源 | sina/theoretical |

---

## 🎯 优势对比

### v3.0 vs v4.0

| 功能 | v3.0 | v4.0 | 改进 |
|------|------|------|------|
| **ETF 价格** | AKShare | **新浪实时** | ✅ 更快速 |
| **合约信息** | Tushare | **新浪期权链** | ✅ 免费 |
| **期权价格** | 理论定价 | **新浪实时** | ✅ 真实市场 |
| **IV 计算** | 昨收价反推 | **市场价反推** | ✅ 更准确 |
| **偏差分析** | 无 | **理论 vs 市场** | ✅ 新增值 |
| **积分消耗** | 1-10 积分/天 | **0 积分** | ✅ 免费 |

---

## 📝 使用场景

### 场景 1: 实时监控股价

```python
# 读取最新数据
with open('data/latest.json') as f:
    data = json.load(f)

etf_price = data['etf_price']
print(f"ETF 当前价：{etf_price} 元")
```

### 场景 2: 寻找套利机会

```python
# 查找理论 vs 市场偏差大的合约
for contract in data['contracts']:
    if contract['price_deviation'] and contract['price_deviation'] > 10:
        print(f"套利机会：{contract['ts_code']}")
        print(f"  理论价：{contract['theoretical_price']:.4f}")
        print(f"  市场价：{contract['market_price']:.4f}")
        print(f"  偏差：{contract['price_deviation']:.1f}%")
```

### 场景 3: 波动率分析

```python
# 分析隐含波动率曲面
ivs = [c['sigma'] for c in data['contracts']]
print(f"平均 IV: {np.mean(ivs)*100:.2f}%")
print(f"最高 IV: {np.max(ivs)*100:.2f}%")
print(f"最低 IV: {np.min(ivs)*100:.2f}%")
```

---

## ⚠️ 注意事项

### 1. 新浪 API 稳定性

- 新浪接口可能偶尔不稳定
- 程序会自动切换到备用数据源
- 建议监控日志中的失败率

### 2. 限流保护

- 严格遵守 1 次/分钟的限制
- 程序已自动实现限流
- 不要手动修改限流参数

### 3. 数据校验

- 定期检查理论价 vs 市场价偏差
- 偏差>20% 可能需要检查数据质量
- 使用多个数据源交叉验证

---

## 📊 性能指标

### 预期性能

| 指标 | 目标 | 说明 |
|------|------|------|
| **新浪成功率** | >95% | 主要数据源 |
| **数据延迟** | <5 秒 | 实时性 |
| **积分消耗** | 0 | 完全免费 |
| **CPU 使用** | <10% | 轻量级 |
| **内存使用** | <100MB | 低内存 |

### 监控建议

```bash
# 查看成功率
grep "新浪成功" option_collector.log | wc -l
grep "新浪失败" option_collector.log | wc -l

# 查看数据延迟
tail -f data/latest.json | jq '.timestamp'
```

---

## 🐛 故障排查

### Q1: 新浪获取失败

**日志**: `新浪获取 ETF 价格失败`

**解决**:
1. 检查网络连接
2. 等待程序自动切换到 AKShare
3. 查看失败率统计

### Q2: 期权合约链为空

**日志**: `新浪获取期权合约链失败`

**解决**:
1. 可能是非交易时间
2. 检查 ETF 代码是否正确
3. 使用预设合约列表

### Q3: 限流等待时间长

**日志**: `新浪限流，等待 55 秒`

**解决**:
1. 正常现象，程序在保护 API
2. 不要频繁重启程序
3. 检查是否有多个实例运行

---

## 📞 技术支持

### 相关文档

- `README_USAGE.md` - v3.0 使用说明
- `github_option_libraries_research.md` - GitHub 库研究
- `py_vollib_guide.md` - py_vollib 指南

### 外部资源

- 新浪财经：http://hq.sinajs.cn/
- py_vollib: https://github.com/jburgess/py_vollib
- AKShare: https://akshare.akfamily.xyz

---

**版本**: v4.0  
**更新日期**: 2026-03-29  
**作者**: Airxia  
**数据源**: 新浪财经（优先）+ AKShare/Tushare（备用）
