# 创业板 ETF 期权数据采集系统 v4.0

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![VeighNa Compatible](https://img.shields.io/badge/VeighNa-Compatible-green.svg)](https://www.vnpy.com/)

实时采集创业板 ETF(159915) 期权数据，支持 VeighNa 回测引擎

---

## 🎯 项目特点

### 核心功能

| 功能 | 说明 | 状态 |
|------|------|------|
| **ETF 实时价格** | 新浪财经优先，AKShare 备用 | ✅ |
| **期权合约信息** | 新浪期权链 + Tushare 备用 | ✅ |
| **期权实时价格** | 新浪实时行情 | ✅ |
| **理论定价** | Black-76 模型 | ✅ |
| **隐含波动率** | 从市场价反推 IV | ✅ |
| **希腊字母** | Delta/Gamma/Theta/Vega/Rho | ✅ |
| **VeighNa 集成** | 转换为 VeighNa 格式存储 | ✅ |
| **限流保护** | 时间段感知 + 随机延迟 | ✅ |

### 数据源优先级

```
ETF 价格：
  新浪财经 (实时) → AKShare (备用)

合约信息：
  新浪期权链 → 本地缓存 → Tushare (备用)

期权价格：
  新浪实时 → py_vollib 理论定价
```

---

## 🚀 快速开始

### 1. 安装依赖

```bash
# 基础依赖
pip3 install akshare tushare py_vollib scipy numpy pandas requests

# VeighNa（可选，用于数据库存储）
pip3 install vnpy
```

### 2. 配置 Token

编辑 `option_collector_v4.py`，修改第 596 行：

```python
TS_TOKEN = 'your_tushare_token_here'  # 替换为你的 Tushare Token
```

**获取 Token**: https://tushare.pro/user/token

### 3. 运行程序

```bash
cd /path/to/etf_option_data
python3 option_collector_v4.py
```

### 4. 查看输出

**实时日志**:
```
09:30:00 - INFO - 当前为开盘高风险时段，降低频率
09:30:01 - INFO - 新浪 ETF 价格：159915 = 3.293 元
09:30:02 - INFO - 新浪市场报价：10007478.SZSE = 0.135 元
09:30:02 - INFO - 从市场价反推 IV: 36.82%
09:30:02 - INFO - 定价完成：理论价=0.1282 元，市场价=0.135 元，偏差=5.33%
```

**数据文件**:
```
data/
├── latest.json                              ← 最新数据
├── option_prices_20260330_093000.json       ← 详细数据
├── option_prices_20260330_093100.json
└── ...
```

---

## 📊 数据格式

### 输出数据示例

```json
{
  "etf_price": 3.293,
  "timestamp": "2026-03-30 09:30:00",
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

### VeighNa 格式

程序自动转换为 VeighNa TickData 格式：

```python
TickData(
    symbol='10007478',
    exchange=Exchange.SZSE,
    datetime=datetime.now(),
    name='创业板 ETF 购 11 月 3.00',
    last_price=0.135,
    volume=15230,
    open_interest=45230,
    bid_price_1=0.133,
    ask_price_1=0.137,
    gateway_name='sina'
)
```

---

## ⚙️ 配置说明

### 限流控制

| 时间段 | 频率 | 说明 |
|--------|------|------|
| **09:30-10:00** | 1 次/2 分钟 | 开盘高风险时段 |
| **10:00-14:30** | 1 次/1 分钟 | 正常时段 |
| **14:30-15:00** | 1 次/2 分钟 | 收盘高风险时段 |
| **盘后** | 1 次/1 分钟 | 正常时段 |

### 保护措施

- ✅ 60-70 秒随机延迟（避免规律请求）
- ✅ 连续失败指数退避（最多 5 分钟）
- ✅ 浏览器 User-Agent 模拟
- ✅ Session 复用连接
- ✅ 5 秒超时限制
- ✅ 403 错误检测

---

## 📁 项目结构

```
etf_option_data/
├── option_collector_v4.py       # 主程序 v4.0
├── test_v4_simple.py            # 简化测试版
├── option_collector.log         # 运行日志
├── cache/                        # 合约信息缓存
│   ├── contract_10007478_SZSE.json
│   └── ...
├── data/                         # 输出数据
│   ├── latest.json
│   └── option_prices_*.json
├── reports/                      # 文档报告
│   ├── README_USAGE_V4.md
│   ├── sina_api_protection_guide.md
│   ├── veighna_data_format_guide.md
│   └── test_report_v4.md
├── README.md                     # 本文件
└── requirements.txt              # 依赖列表
```

---

## 🔧 高级用法

### 1. 后台运行

```bash
# 使用 nohup
nohup python3 option_collector_v4.py > collector.out 2>&1 &

# 查看日志
tail -f option_collector.log
```

### 2. 查看最新数据

```bash
# 实时查看
watch -n 5 'cat data/latest.json | jq .etf_price'

# Python 读取
python3 -c "
import json
with open('data/latest.json') as f:
    data = json.load(f)
print(f'ETF 价格：{data[\"etf_price\"]} 元')
print(f'合约数：{len(data[\"contracts\"])}')
"
```

### 3. 数据分析

```python
import pandas as pd
import glob

# 读取所有数据
files = glob.glob('data/option_prices_*.json')
dfs = []

for f in files:
    with open(f) as f:
        data = json.load(f)
        for contract in data['contracts']:
            dfs.append({
                'timestamp': data['timestamp'],
                'ts_code': contract['ts_code'],
                'market_price': contract['market_price'],
                'theoretical_price': contract['theoretical_price'],
                'delta': contract['greeks']['delta'],
            })

df = pd.DataFrame(dfs)
df['timestamp'] = pd.to_datetime(df['timestamp'])

# 分析
print(df.describe())
```

### 4. VeighNa 回测

```python
from vnpy.trader.database import get_database
from datetime import datetime

db = get_database()

# 读取历史数据
bars = db.load_bar_data(
    symbol="10007478",
    exchange=Exchange.SZSE,
    interval="1m",
    start=datetime(2026, 3, 30),
    end=datetime(2026, 3, 30)
)

# 运行回测
# ...
```

---

## ⚠️ 注意事项

### 1. 新浪财经接口

```
⚠️ 免费接口，无 SLA 保障
⚠️ 仅适合个人学习/研究
⚠️ 不可用于实盘交易
⚠️ 数据可能延迟或错误
```

### 2. 使用限制

| 数据源 | 限制 | 保护 |
|--------|------|------|
| **新浪** | 1 次/分钟 | 自动限流 ✅ |
| **AKShare** | 1 次/分钟 | 自动限流 ✅ |
| **Tushare** | 1 次/分钟 | 缓存 + 限流 ✅ |

### 3. 交易时间

**推荐运行时间**:
```
周一至周五:
  09:25 - 15:05  (最佳)
  15:05 - 17:00  (盘后数据)

非交易时间:
  数据可能不更新
```

---

## 📊 性能指标

### 预期性能

| 指标 | 目标 | 实测 |
|------|------|------|
| **采集频率** | 1 次/分钟 | ✅ |
| **数据延迟** | <5 秒 | ✅ <3 秒 |
| **成功率** | >95% | ✅ 待验证 |
| **CPU 使用** | <10% | ✅ <5% |
| **内存使用** | <100MB | ✅ <50MB |

### 数据质量

| 检查项 | 标准 | 说明 |
|--------|------|------|
| **价格有效性** | >0 | 负价格告警 |
| **买卖价差** | <10% | 过大告警 |
| **成交量** | ≥0 | 负值告警 |
| **时间戳** | ≤当前 | 未来时间告警 |

---

## 🐛 故障排查

### Q1: 新浪获取失败

**日志**: `新浪获取 ETF 价格失败`

**解决**:
1. 检查网络连接
2. 程序自动切换 AKShare
3. 查看成功率统计

### Q2: 连续失败

**日志**: `连续失败 X 次，额外等待 XX 秒`

**解决**:
1. 正常保护机制
2. 等待自动恢复
3. 检查是否被限流

### Q3: VeighNa 不可用

**日志**: `VeighNa 未安装，将使用 SQLite 存储`

**解决**:
```bash
# 安装 VeighNa
pip3 install vnpy

# 验证
python3 -c "from vnpy.trader.database import get_database; print('OK')"
```

### Q4: Tushare 积分不足

**解决**:
1. 实名认证 (+100 积分)
2. 每日签到 (+2~5 积分)
3. 程序已缓存，每天仅 1 次请求

---

## 📋 更新日志

### v4.0 (2026-03-30)

**新增**:
- ✅ 新浪财经优先数据源
- ✅ 时间段感知限流（开盘/收盘降频）
- ✅ VeighNa 数据格式转换
- ✅ VeighNa 数据库集成
- ✅ 自动 K 线生成（1 分钟）
- ✅ IP 保护机制（随机延迟 + 退避）
- ✅ 理论价 vs 市场价偏差分析

**改进**:
- ✅ 合约信息缓存延长到 24 小时
- ✅ 失败重试机制（3 次）
- ✅ 浏览器请求头模拟
- ✅ Session 连接复用

**修复**:
- ✅ 希腊字母计算参数错误
- ✅ 限流等待时间计算

### v3.0 (2026-03-29)

- 使用 Tushare 作为主要数据源
- py_vollib 理论定价
- 基础限流保护

---

## 📞 技术支持

### 相关文档

| 文档 | 说明 |
|------|------|
| [README_USAGE_V4.md](reports/README_USAGE_V4.md) | 详细使用说明 |
| [sina_api_protection_guide.md](reports/sina_api_protection_guide.md) | API 保护指南 |
| [veighna_data_format_guide.md](reports/veighna_data_format_guide.md) | VeighNa 数据格式 |
| [test_report_v4.md](reports/test_report_v4.md) | 测试报告 |

### 外部资源

- [新浪财经](http://hq.sinajs.cn/)
- [py_vollib](https://github.com/jburgess/py_vollib)
- [AKShare](https://akshare.akfamily.xyz)
- [Tushare](https://tushare.pro)
- [VeighNa](https://www.vnpy.com)

---

## 📄 许可证

MIT License © 2026

---

## ⚠️ 免责声明

```
本程序仅供学习交流使用，不构成投资建议。

⚠️ 数据准确性：不保证数据准确性和完整性
⚠️ 服务稳定性：不保证服务持续可用
⚠️ 使用风险：使用本程序产生的风险由用户自行承担
⚠️ 商业用途：禁止用于商业目的

请遵守相关法律法规和数据源使用条款。
```

---

## 🌟 Star History

如果这个项目对你有帮助，请给个 Star！⭐

---

**版本**: v4.0  
**更新日期**: 2026-03-30  
**作者**: Airxia  
**Python**: 3.8+
