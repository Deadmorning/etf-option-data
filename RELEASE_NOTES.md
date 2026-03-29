# 📢 项目发布说明

## 🎉 项目已发布到 GitHub

**仓库地址**: https://github.com/Deadmorning/etf-option-data

**发布时间**: 2026-03-30

---

## 📦 项目内容

### 核心功能

- ✅ 新浪财经实时数据源（优先）
- ✅ AKShare/Tushare 备用数据源
- ✅ Black-76 期权定价模型
- ✅ 隐含波动率反推计算
- ✅ 希腊字母计算（Delta/Gamma/Theta/Vega/Rho）
- ✅ VeighNa 数据格式转换
- ✅ 时间段感知限流保护
- ✅ IP 保护机制

### 文件清单

```
etf-option-data/
├── README.md                      # 项目说明
├── README_USAGE_V4.md             # 使用指南
├── option_collector_v4.py         # 主程序 v4.0
├── test_v4_simple.py              # 简化测试版
├── config.py                      # 配置文件
├── requirements.txt               # 依赖列表
├── .gitignore                     # Git 忽略文件
└── reports/                       # 详细文档
    ├── contract_cache_optimization.md
    ├── github_option_libraries_research.md
    ├── py_vollib_guide.md
    ├── sina_api_protection_guide.md
    ├── test_report_v4.md
    ├── tushare_data_fields_explanation.md
    ├── tushare_option_data_guide.md
    └── veighna_data_format_guide.md
```

---

## 🚀 快速开始

### 1. 克隆项目

```bash
git clone https://github.com/Deadmorning/etf-option-data.git
cd etf-option-data
```

### 2. 安装依赖

```bash
pip3 install -r requirements.txt
```

### 3. 配置 Token

编辑 `config.py`，填入你的 Tushare Token：

```python
TS_TOKEN = 'your_tushare_token_here'
```

### 4. 运行测试

```bash
python3 test_v4_simple.py
```

### 5. 运行主程序

```bash
python3 option_collector_v4.py
```

---

## 📊 测试结果

### 基本功能测试

| 测试项 | 结果 | 说明 |
|--------|------|------|
| **ETF 价格获取** | ✅ 通过 | AKShare 获取 3.293 元 |
| **备用切换** | ✅ 通过 | 新浪→AKShare 自动切换 |
| **Black-76 定价** | ✅ 通过 | Call=0.1282, Put=0.1352 |
| **希腊字母** | ✅ 通过 | Delta=0.5105 (符合理论) |
| **隐含波动率** | ✅ 通过 | IV=36.82%, 验证偏差 0 |
| **数据保存** | ✅ 通过 | JSON 文件正常生成 |

**详细报告**: [reports/test_report_v4.md](reports/test_report_v4.md)

---

## 📋 版本信息

### v4.0 (2026-03-30)

**新增功能**:
- 新浪财经优先数据源
- 时间段感知限流（开盘/收盘降频）
- VeighNa 数据格式转换
- IP 保护机制（随机延迟 + 指数退避）
- 理论价 vs 市场价偏差分析

**改进**:
- 合约信息缓存延长到 24 小时
- 失败重试机制（3 次）
- 浏览器请求头模拟
- Session 连接复用

**已知问题**:
- ⏳ VeighNa 集成需单独安装
- ⏳ 非交易时间新浪接口不可用（正常）

---

## 📖 文档说明

| 文档 | 说明 |
|------|------|
| [README.md](README.md) | 项目总览和快速开始 |
| [README_USAGE_V4.md](reports/README_USAGE_V4.md) | 详细使用说明 |
| [sina_api_protection_guide.md](reports/sina_api_protection_guide.md) | API 保护指南 |
| [veighna_data_format_guide.md](reports/veighna_data_format_guide.md) | VeighNa 数据格式 |
| [test_report_v4.md](reports/test_report_v4.md) | 测试报告 |

---

## ⚠️ 使用须知

### 数据源限制

```
⚠️ 新浪财经接口：
  - 免费接口，无 SLA 保障
  - 仅适合个人学习/研究
  - 不可用于实盘交易
  - 并发过高可能被限流

⚠️ Tushare:
  - 需要注册获取 Token
  - 基础功能免费（100 积分）
  - 高级功能需更多积分
```

### 推荐运行时间

```
周一至周五:
  09:25 - 15:05  (最佳，交易时间)
  15:05 - 17:00  (盘后数据)

非交易时间:
  数据可能不更新
```

---

## 🤝 贡献指南

### 提交 Issue

遇到问题请提交 Issue，包含：
- 问题描述
- 复现步骤
- 错误日志
- 环境信息（Python 版本、系统）

### 提交 PR

欢迎提交 PR 改进项目：
- 修复 bug
- 新增功能
- 改进文档
- 优化性能

---

## 📄 许可证

MIT License

---

## 📞 联系方式

- **GitHub**: [@Deadmorning](https://github.com/Deadmorning)
- **项目**: [etf-option-data](https://github.com/Deadmorning/etf-option-data)

---

## 🌟 支持项目

如果这个项目对你有帮助，请：

1. ⭐ 给个 Star
2. 🍴 Fork 并改进
3. 📢 推荐给朋友

---

**最后更新**: 2026-03-30  
**版本**: v4.0  
**状态**: ✅ 已发布
