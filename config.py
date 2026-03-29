# -*- coding: utf-8 -*-
"""
配置文件

可根据实际需求修改配置参数
"""

# ==================== 数据采集配置 ====================

# ETF 代码
ETF_CODE = "159915"

# ETF 名称（用于 AKShare 查询）
ETF_NAME = "创业板 ETF"

# 交易所
EXCHANGE = "深交所"

# ==================== 采集时间配置 ====================

# 开始采集时间（格式：HH:MM）
START_TIME = "09:29"

# 结束采集时间（格式：HH:MM）
END_TIME = "15:01"

# 采集间隔（秒）
COLLECT_INTERVAL = 60  # 1 分钟

# ==================== 数据库配置 ====================

# 数据库类型：sqlite / mysql / mongodb
DATABASE_TYPE = "sqlite"

# SQLite 数据库路径
SQLITE_DB_PATH = "~/.vntrading/data/option_data.db"

# MySQL 配置（如使用 MySQL）
MYSQL_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "",
    "database": "vnpy"
}

# MongoDB 配置（如使用 MongoDB）
MONGODB_CONFIG = {
    "host": "localhost",
    "port": 27017,
    "user": "",
    "password": "",
    "database": "vnpy"
}

# ==================== 日志配置 ====================

# 日志级别：DEBUG / INFO / WARNING / ERROR
LOG_LEVEL = "INFO"

# 日志文件路径
LOG_FILE = "option_data_collector.log"

# 日志格式
LOG_FORMAT = "%(asctime)s - %(levelname)s - %(message)s"

# ==================== 重试配置 ====================

# 最大重试次数
MAX_RETRY = 3

# 重试间隔（秒）
RETRY_INTERVAL = 5

# ==================== 数据验证配置 ====================

# 是否验证数据完整性
VALIDATE_DATA = True

# 数据缺失时的处理方式：'skip' / 'fill_na' / 'error'
MISSING_DATA_ACTION = 'fill_na'

# 填充缺失值的值
FILL_VALUE = None  # None 表示使用 NaN

# ==================== 性能优化配置 ====================

# 是否启用多线程采集
ENABLE_MULTITHREADING = False

# 线程数（仅在启用多线程时有效）
THREAD_COUNT = 4

# 请求延迟（秒），避免被封禁
REQUEST_DELAY = 1.0  # 1 秒延迟

# ==================== 通知配置 ====================

# 是否启用错误通知
ENABLE_ERROR_NOTIFICATION = False

# 通知方式：'email' / 'wechat' / 'dingtalk'
NOTIFICATION_METHOD = 'email'

# 邮件通知配置
EMAIL_CONFIG = {
    "smtp_server": "smtp.example.com",
    "smtp_port": 587,
    "sender": "your_email@example.com",
    "password": "your_password",
    "receivers": ["receiver@example.com"]
}
