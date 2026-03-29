# VeighNa 数据格式转换与存储指南

## 📊 数据格式转换流程

```
原始数据（新浪/AKShare/Tushare）
        ↓
数据清洗（统一字段名、类型）
        ↓
VeighNa TickData 格式
        ↓
VeighNa 数据库 / JSON 文件
        ↓
VeighNa 回测引擎
```

---

## 🎯 VeighNa 标准格式

### TickData 字段

| 字段 | 类型 | 说明 | 来源 |
|------|------|------|------|
| **symbol** | str | 合约代码 | 新浪 code |
| **exchange** | Exchange | 交易所 | SZSE/SHSE |
| **datetime** | datetime | 时间戳 | 当前时间 |
| **name** | str | 合约名称 | 新浪 name |
| **last_price** | float | 最新价 | 新浪 last_price |
| **open_price** | float | 开盘价 | 新浪 open |
| **high_price** | float | 最高价 | 新浪 high |
| **low_price** | float | 最低价 | 新浪 low |
| **pre_close** | float | 昨收盘 | 新浪 pre_close |
| **volume** | float | 成交量 | 新浪 volume |
| **turnover** | float | 成交额 | 新浪 turnover |
| **open_interest** | float | 持仓量 | 新浪 open_interest |
| **bid_price_1** | float | 买一价 | 新浪 bid_price |
| **ask_price_1** | float | 卖一价 | 新浪 ask_price |
| **gateway_name** | str | 数据源 | "sina" |

### BarData 字段（K 线）

| 字段 | 类型 | 说明 | 生成方式 |
|------|------|------|---------|
| **symbol** | str | 合约代码 | 同 Tick |
| **exchange** | Exchange | 交易所 | 同 Tick |
| **datetime** | datetime | K 线时间 | Tick 时间 |
| **interval** | str | 周期 | "1m" |
| **open_price** | float | 开盘价 | 第一个 Tick |
| **high_price** | float | 最高价 | 60 个 Tick 最高 |
| **low_price** | float | 最低价 | 60 个 Tick 最低 |
| **close_price** | float | 收盘价 | 最后一个 Tick |
| **volume** | float | 成交量 | 60 个 Tick 总和 |
| **turnover** | float | 成交额 | 60 个 Tick 总和 |
| **open_interest** | float | 持仓量 | 最后一个 Tick |
| **gateway_name** | str | 数据源 | "sina" |

---

## 🔄 数据清洗规则

### 字段映射

```python
# 新浪 → VeighNa
sina_data = {
    'code': '10007478',      → symbol: '10007478'
    'name': '创业板 ETF 购 11 月 3.00', → name: 同左
    'last_price': 0.135,     → last_price: 0.135
    'volume': 15230,         → volume: 15230
    'open_interest': 45230,  → open_interest: 45230
}
```

### 数据验证

```python
# 价格验证
if price < 0:
    logger.warning(f"负价格：{price}")
    price = 0

# 成交量验证
if volume < 0:
    logger.warning(f"负成交量：{volume}")
    volume = 0

# 时间戳验证
if datetime > datetime.now():
    logger.warning(f"未来时间：{datetime}")
    datetime = datetime.now()
```

---

## 📁 存储方案

### 方案 1: VeighNa 数据库（推荐）

```python
# 连接数据库
from vnpy.trader.database import get_database
db = get_database()

# 保存 Tick 数据
db.save_tick_data("sina", [tick1, tick2, ...])

# 保存 K 线数据
db.save_bar_data("sina", [bar1, bar2, ...])
```

**优点**:
- ✅ 与 VeighNa 回测引擎无缝对接
- ✅ 支持高效查询
- ✅ 自动索引
- ✅ 数据压缩

**缺点**:
- ⚠️ 需要安装 VeighNa
- ⚠️ 数据库维护

---

### 方案 2: JSON 文件（备用）

```python
# 保存数据
data = {
    'etf_price': 3.293,
    'timestamp': '2026-03-29 09:30:00',
    'contracts': [
        {
            'ts_code': '10007478.SZSE',
            'market_price': 0.135,
            'theoretical_price': 0.1282,
            'greeks': {...}
        }
    ]
}

with open('data/option_prices_20260329_093000.json', 'w') as f:
    json.dump(data, f, indent=2)
```

**优点**:
- ✅ 无需额外依赖
- ✅ 易于查看和编辑
- ✅ 便于备份

**缺点**:
- ⚠️ 查询效率低
- ⚠️ 文件较大
- ⚠️ 需要转换才能回测

---

## 🎯 回测数据准备

### 从 VeighNa 数据库读取

```python
from vnpy.trader.database import get_database
from datetime import datetime

db = get_database()

# 读取 Tick 数据
ticks = db.load_tick_data(
    symbol="10007478",
    exchange=Exchange.SZSE,
    start=datetime(2026, 3, 29),
    end=datetime(2026, 3, 29)
)

# 读取 K 线数据
bars = db.load_bar_data(
    symbol="10007478",
    exchange=Exchange.SZSE,
    interval="1m",
    start=datetime(2026, 3, 29),
    end=datetime(2026, 3, 29)
)
```

### 从 JSON 文件读取

```python
import pandas as pd
import glob

# 读取所有文件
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
                'gamma': contract['greeks']['gamma'],
            })

# 转换为 DataFrame
df = pd.DataFrame(dfs)
df['timestamp'] = pd.to_datetime(df['timestamp'])
```

---

## 📊 数据质量检查

### 实时检查

```python
def check_data_quality(tick: TickData) -> bool:
    """检查 Tick 数据质量"""
    
    # 价格检查
    if tick.last_price <= 0:
        logger.warning(f"价格异常：{tick.last_price}")
        return False
    
    # 买卖价差检查
    spread = tick.ask_price_1 - tick.bid_price_1
    if spread < 0:
        logger.warning(f"买卖价差为负：{spread}")
        return False
    if spread > tick.last_price * 0.1:  # 价差超过 10%
        logger.warning(f"买卖价差过大：{spread}")
        return False
    
    # 成交量检查
    if tick.volume < 0:
        logger.warning(f"成交量为负：{tick.volume}")
        return False
    
    return True
```

### 盘后检查

```python
def daily_data_check(date: str):
    """每日数据质量检查"""
    
    # 读取当天数据
    ticks = db.load_tick_data(..., start=date, end=date)
    
    # 统计
    total = len(ticks)
    missing_price = sum(1 for t in ticks if t.last_price == 0)
    negative_volume = sum(1 for t in ticks if t.volume < 0)
    
    # 报告
    logger.info(f"数据质量报告 ({date}):")
    logger.info(f"  总记录数：{total}")
    logger.info(f"  缺失价格：{missing_price} ({missing_price/total*100:.2f}%)")
    logger.info(f"  负成交量：{negative_volume} ({negative_volume/total*100:.2f}%)")
    
    # 告警
    if missing_price/total > 0.05:
        logger.warning("缺失价格超过 5%")
    if negative_volume/total > 0.01:
        logger.warning("负成交量超过 1%")
```

---

## 🔧 VeighNa 安装与配置

### 安装

```bash
# 安装 VeighNa
pip3 install vnpy

# 验证安装
python3 -c "from vnpy.trader.database import get_database; print('VeighNa 可用')"
```

### 数据库配置

```python
# VeighNa 默认使用 SQLite
# 数据库位置：~/.vntrading/data/

# 也可以使用 MySQL/MongoDB
# 配置文件：~/.vntrading/vnpy_setting.json

{
    "database.database": "sqlite",
    "database.name": "veighna.db"
}
```

---

## 📈 回测验证流程

### 1. 数据采集

```bash
# 运行采集程序
python3 option_collector_v4.py
```

### 2. 数据检查

```python
# 检查数据质量
python3 check_data_quality.py --date 2026-03-29
```

### 3. 回测策略

```python
# 使用 VeighNa 回测引擎
from vnpy.trader.engine import MainEngine
from vnpy_ctastrategy import CtaStrategyApp

# 加载历史数据
bars = db.load_bar_data(...)

# 运行回测
engine.run_backtest(strategy_class, bars)
```

### 4. 结果分析

```python
# 分析回测结果
import pandas as pd

# 读取交易记录
trades = pd.read_csv('backtest_trades.csv')

# 计算指标
total_return = trades['pnl'].sum()
win_rate = (trades['pnl'] > 0).sum() / len(trades)
sharpe = trades['pnl'].mean() / trades['pnl'].std() * np.sqrt(252)

print(f"总收益：{total_return}")
print(f"胜率：{win_rate*100:.1f}%")
print(f"夏普比率：{sharpe:.2f}")
```

---

## ⚠️ 注意事项

### 1. 时间戳同步

```python
# 确保所有数据源使用相同时间基准
# 建议使用北京时间（UTC+8）

from datetime import datetime, timezone, timedelta

# 北京时间
bj_time = datetime.now(timezone(timedelta(hours=8)))
```

### 2. 除权除息处理

```python
# ETF 期权需要注意除权除息
# 行权价会调整，需要更新合约信息

# 程序会自动从新浪获取最新合约信息
# 但需要定期检查缓存是否过期
```

### 3. 合约到期处理

```python
# 期权合约有到期日
# 到期后需要切换到新合约

# 程序会自动检查到期日
if expiry_date <= datetime.now():
    logger.warning(f"合约已到期：{ts_code}")
    # 跳过该合约
```

---

## 📋 数据字段对照表

### 新浪 → VeighNa

| 新浪字段 | VeighNa 字段 | 转换 |
|---------|-------------|------|
| code | symbol | 直接映射 |
| name | name | 直接映射 |
| last_price | last_price | 直接映射 |
| bid_price | bid_price_1 | 直接映射 |
| ask_price | ask_price_1 | 直接映射 |
| volume | volume | 直接映射 |
| open_interest | open_interest | 直接映射 |
| - | exchange | 根据代码推断 |
| - | datetime | 当前时间 |
| - | gateway_name | "sina" |

### AKShare → VeighNa

| AKShare 字段 | VeighNa 字段 | 转换 |
|------------|-------------|------|
| 代码 | symbol | 直接映射 |
| 最新价 | last_price | 直接映射 |
| 成交量 | volume | 直接映射 |
| - | exchange | "SZSE" |
| - | datetime | 当前时间 |
| - | gateway_name | "akshare" |

### Tushare → VeighNa

| Tushare 字段 | VeighNa 字段 | 转换 |
|------------|-------------|------|
| ts_code | symbol | 去除交易所后缀 |
| close | last_price | 使用收盘价 |
| vol | volume | 直接映射 |
| oi | open_interest | 直接映射 |
| - | exchange | 根据代码推断 |
| - | datetime | trade_date 解析 |
| - | gateway_name | "tushare" |

---

## 🎯 最佳实践

### 1. 数据存储策略

```
实时数据:
  - VeighNa 数据库（主）
  - JSON 文件（备用）

历史数据:
  - 每天一个 JSON 文件
  - 每月合并一次
  - 定期备份到云存储
```

### 2. 数据清理策略

```python
# 清理 30 天前的详细数据
def cleanup_old_data(days=30):
    cutoff = datetime.now() - timedelta(days=days)
    
    # 删除旧文件
    for f in glob.glob('data/option_prices_*.json'):
        file_time = datetime.fromtimestamp(os.path.getmtime(f))
        if file_time < cutoff:
            os.remove(f)
            logger.info(f"删除旧文件：{f}")
```

### 3. 数据备份策略

```bash
# 每天备份
tar -czf data_backup_$(date +%Y%m%d).tar.gz data/

# 上传到云存储
aws s3 cp data_backup_*.tar.gz s3://my-bucket/option-data/
```

---

**文档版本**: v1.0  
**更新日期**: 2026-03-29  
**适用程序**: option_collector_v4.py
