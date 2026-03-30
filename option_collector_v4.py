# -*- coding: utf-8 -*-
"""
创业板 ETF 期权实时数据采集系统 v4.0

数据源优先级:
1. ETF 价格：新浪财经 > AKShare
2. 合约信息：新浪财经 > Tushare（备用）
3. 期权行情：新浪财经（实时）> py_vollib 理论定价

限流控制:
- 新浪财经：1 次/分钟
- AKShare: 1 次/分钟
- Tushare: 1 次/分钟（备用）

作者：Airxia
日期：2026-03-29
"""

import akshare as ak
import tushare as ts
import pandas as pd
import numpy as np
from datetime import datetime, timedelta, time
import time as time_module
import logging
from typing import Dict, Optional, List
from scipy.optimize import brentq
import json
import os
import requests
import re

# py_vollib 导入
from py_vollib.black import black
from py_vollib.black.greeks.analytical import delta, gamma, theta, vega, rho

# VeighNa 导入（可选）
try:
    from vnpy.trader.database import get_database
    from vnpy.trader.object import TickData, BarData
    from vnpy.trader.constant import Exchange
    VEQNA_AVAILABLE = True
except ImportError:
    VEQNA_AVAILABLE = False

# 稍后在 main 中初始化 logger 后会打印状态

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('option_collector.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class SinaOptionAPI:
    """新浪财经期权数据接口（带保护措施）"""
    
    def __init__(self):
        self.last_call = None
        self.base_url = "http://hq.sinajs.cn/list="
        self.session = requests.Session()
        
        # 添加请求头，模拟浏览器
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Connection': 'keep-alive',
        }
        
        # 统计
        self.success_count = 0
        self.fail_count = 0
        self.consecutive_fails = 0
        
        # 退避参数
        self.base_wait = 60.0  # 基础等待 60 秒
        self.max_wait = 300.0  # 最大等待 5 分钟
        
        logger.info("新浪 API 初始化完成（带保护措施）")
        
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
            时间段类型：'trading' | 'lunch_break' | 'pre_market' | 'after_market'
        """
        now = datetime.now().time()
        
        if time(9, 30) <= now <= time(11, 30):
            return 'trading_am'  # 上午交易
        elif time(11, 30) < now < time(13, 0):
            return 'lunch_break'  # 午休
        elif time(13, 0) <= now <= time(15, 0):
            return 'trading_pm'  # 下午交易
        elif now < time(9, 30):
            return 'pre_market'  # 盘前
        else:
            return 'after_market'  # 盘后
    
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
                # 开盘高风险时段：2 分钟 + 随机 0-20 秒
                min_interval = 120.0 + np.random.uniform(0, 20)
                logger.debug("当前为开盘高风险时段，降低频率")
            elif time(14, 30) <= current_time <= time(15, 0):
                # 收盘高风险时段：2 分钟 + 随机 0-20 秒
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
    
    def _check_rate_limit(self, response):
        """检查是否被限流"""
        # 检查响应状态
        if response.status_code == 403:
            logger.warning("检测到 403 错误，可能被限流")
            return True
        
        # 检查响应内容
        if '访问过于频繁' in response.text or 'frequency' in response.text.lower():
            logger.warning("检测到频率限制提示")
            return True
        
        return False
    
    def get_etf_price(self, etf_code: str = "159915") -> Optional[float]:
        """
        从新浪获取 ETF 实时价格（带重试和退避）
        
        Args:
            etf_code: ETF 代码（159915）
            
        Returns:
            ETF 实时价格
        """
        max_retries = 3
        
        for attempt in range(max_retries):
            self._rate_limit()
            
            try:
                # 新浪 ETF 接口
                if etf_code.startswith("15"):
                    symbol = f"sh{etf_code}"  # 深交所 ETF
                else:
                    symbol = f"sz{etf_code}"
                
                url = f"{self.base_url}{symbol}"
                response = self.session.get(url, headers=self.headers, timeout=5)
                
                # 检查是否被限流
                if self._check_rate_limit(response):
                    self.consecutive_fails += 1
                    logger.warning(f"可能被限流，连续失败{self.consecutive_fails}次")
                    if attempt < max_retries - 1:
                        continue
                    return None
                
                if response.status_code == 200:
                    data_str = response.text
                    if '=' in data_str:
                        data = data_str.split('=')[1].strip('"').split(',')
                        if len(data) > 3:
                            price = float(data[3])  # 当前价
                            
                            # 重置失败计数
                            self.success_count += 1
                            self.consecutive_fails = 0
                            
                            logger.info(f"新浪 ETF 价格：{etf_code} = {price:.3f} 元")
                            return price
                
                # 请求失败
                self.fail_count += 1
                self.consecutive_fails += 1
                logger.debug(f"新浪 ETF 价格获取失败（尝试{attempt+1}/{max_retries}）")
                
            except Exception as e:
                self.fail_count += 1
                self.consecutive_fails += 1
                logger.debug(f"新浪获取 ETF 价格异常（尝试{attempt+1}/{max_retries}）: {e}")
        
        logger.warning(f"新浪 ETF 价格获取失败，连续失败{self.consecutive_fails}次")
        return None
    
    def get_option_chain(self, etf_code: str = "159915") -> Optional[List[Dict]]:
        """
        从 AKShare 获取期权合约链（新浪接口已废弃）
        
        Args:
            etf_code: ETF 代码
            
        Returns:
            合约列表，包含基本信息
        """
        # 不调用 _rate_limit，因为使用 AKShare
        
        try:
            # 使用 AKShare 获取深交所期权数据
            df = ak.option_current_day_szse()
            
            if df.empty:
                logger.warning("AKShare 未获取到深交所期权数据")
                return None
            
            # 筛选目标 ETF 的合约
            # 列名：'标的证券简称 (代码)'
            col_underlying = df.columns[4]  # 标的证券简称 (代码)
            col_type = df.columns[5]  # 合约类型
            col_strike = df.columns[6]  # 行权价
            col_exp = df.columns[10]  # 到期日
            col_code = df.columns[2]  # 合约代码
            
            # 筛选
            underlying_filter = df[col_underlying].str.contains(etf_code, na=False)
            df_filtered = df[underlying_filter]
            
            if df_filtered.empty:
                logger.warning(f"AKShare 未找到 {etf_code} 相关的期权合约")
                return None
            
            contracts = []
            for _, row in df_filtered.iterrows():
                # 转换合约类型
                option_type = 'call' if row[col_type] == '认购' else 'put'
                
                # 转换到期日格式
                try:
                    exp_date = row[col_exp].strftime('%Y%m%d') if hasattr(row[col_exp], 'strftime') else str(row[col_exp]).replace('-', '')
                except:
                    exp_date = str(row[col_exp])
                
                contract = {
                    'ts_code': row[col_code],
                    'name': row[df.columns[3]],  # 合约简称
                    'option_type': option_type,
                    'strike_price': float(row[col_strike]),
                    'exp_date': exp_date,
                    'bid_price': 0,
                    'ask_price': 0,
                    'last_price': 0,
                    'volume': 0,
                    'open_interest': 0,
                    'change_percent': 0,
                    'source': 'akshare_szse'
                }
                contracts.append(contract)
            
            if contracts:
                logger.info(f"AKShare 获取期权合约链：{len(contracts)} 个合约 ({etf_code})")
                return contracts
            else:
                return None
                
        except Exception as e:
            logger.error(f"AKShare 获取期权合约链失败：{e}")
            import traceback
            traceback.print_exc()
            return None
    
    def get_option_price(self, ts_code: str) -> Optional[Dict]:
        """
        从新浪获取单个期权合约实时价格（带重试）
        
        接口格式：CON_OP_{合约编码}
        例如：CON_OP_90006465 → 159915C2606M003200
        
        Args:
            ts_code: 合约代码（如：159915C2606M003200）
            
        Returns:
            期权价格数据
        """
        max_retries = 3
        
        for attempt in range(max_retries):
            self._rate_limit()
            
            try:
                # 从缓存文件加载合约编码映射
                if not hasattr(self, '_contract_code_map'):
                    try:
                        import os
                        map_file = 'cache/contract_code_map.json'
                        if os.path.exists(map_file):
                            with open(map_file, 'r', encoding='utf-8') as f:
                                map_data = json.load(f)
                                self._contract_code_map = map_data.get('contracts', {})
                                logger.debug(f"加载合约编码映射：{len(self._contract_code_map)} 个")
                        else:
                            self._contract_code_map = {}
                    except Exception as e:
                        logger.warning(f"加载合约编码映射失败：{e}")
                        self._contract_code_map = {}
                
                # 获取合约编码（支持带 .SZSE 后缀的 ts_code）
                ts_code_raw = ts_code.replace('.SZSE', '').replace('.SHSE', '')
                contract_info = self._contract_code_map.get(ts_code_raw, {})
                if not contract_info:
                    contract_info = self._contract_code_map.get(ts_code, {})
                sina_code = contract_info.get('contract_num', '')
                
                if not sina_code:
                    logger.debug(f"未找到合约编码：{ts_code}，使用理论定价")
                    return None
                
                # 新浪期权实时接口：CON_OP_{合约编码}
                url = f"{self.base_url}CON_OP_{sina_code}"
                
                response = self.session.get(url, headers=self.headers, timeout=5)
                
                # 检查是否被限流
                if self._check_rate_limit(response):
                    self.consecutive_fails += 1
                    if attempt < max_retries - 1:
                        continue
                    return None
                
                if response.status_code == 200:
                    data_str = response.text
                    if '=' in data_str and len(data_str.split('=')) > 1:
                        data = data_str.split('=')[1].strip('"').split(',')
                        if len(data) > 10:
                            price_data = {
                                'ts_code': ts_code,
                                'bid_price': float(data[0]) if data[0] else 0,
                                'ask_price': float(data[1]) if data[1] else 0,
                                'last_price': float(data[2]) if data[2] else 0,
                                'volume': float(data[8]) if data[8] else 0,
                                'open_interest': float(data[10]) if data[10] else 0,
                                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                                'source': 'sina'
                            }
                            
                            # 重置失败计数
                            self.success_count += 1
                            self.consecutive_fails = 0
                            
                            logger.debug(f"新浪期权价格：{ts_code} = {price_data['last_price']:.4f} 元")
                            return price_data
                
                # 请求失败
                self.fail_count += 1
                self.consecutive_fails += 1
                logger.debug(f"新浪期权价格获取失败（尝试{attempt+1}/{max_retries}）")
                
            except Exception as e:
                self.fail_count += 1
                self.consecutive_fails += 1
                logger.debug(f"新浪期权价格获取异常（尝试{attempt+1}/{max_retries}）: {e}")
        
        return None
    
    def get_status_report(self) -> Dict:
        """获取 API 状态报告"""
        total = self.success_count + self.fail_count
        return {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'success': self.success_count,
            'fail': self.fail_count,
            'success_rate': self.success_count / total * 100 if total > 0 else 0,
            'consecutive_fails': self.consecutive_fails,
            'last_call': self.last_call.strftime('%Y-%m-%d %H:%M:%S') if self.last_call else None
        }


class OptionPricingEngine:
    """期权定价引擎（基于 py_vollib）"""
    
    def __init__(self, risk_free_rate: float = 0.025):
        self.r = risk_free_rate
        logger.info(f"定价引擎初始化完成，无风险利率：{risk_free_rate*100:.2f}%")
    
    def black_price(self, flag: str, F: float, K: float, t: float, 
                    sigma: float) -> float:
        """Black-76 模型计算期权价格"""
        return black(flag, F, K, t, self.r, sigma)
    
    def implied_volatility(self, price: float, F: float, K: float, 
                          t: float, flag: str) -> float:
        """计算隐含波动率"""
        def objective(sigma):
            return self.black_price(flag, F, K, t, sigma) - price
        try:
            iv = brentq(objective, 0.001, 5.0)
            return iv
        except Exception as e:
            logger.warning(f"隐含波动率计算失败：{e}")
            return np.nan
    
    def calculate_greeks(self, flag: str, F: float, K: float, t: float, 
                        sigma: float) -> Dict[str, float]:
        """计算希腊字母"""
        return {
            'delta': delta(flag, F, K, t, self.r, sigma),
            'gamma': gamma(flag, F, K, t, self.r, sigma),
            'theta': theta(flag, F, K, t, self.r, sigma),
            'vega': vega(flag, F, K, t, self.r, sigma),
            'rho': rho(flag, F, K, t, self.r, sigma)
        }


class VeighNaDataConverter:
    """数据格式转换器（转换为 VeighNa 标准格式）"""
    
    def __init__(self):
        if VEQNA_AVAILABLE:
            logger.info("VeighNa 数据转换器初始化")
        else:
            logger.debug("VeighNa 数据转换器初始化（VeighNa 不可用）")
    
    def convert_etf_tick(self, price_data: Dict, etf_code: str = "159915") -> Optional[TickData]:
        """
        转换 ETF 实时价格为 VeighNa TickData 格式
        
        Args:
            price_data: 价格数据字典
            etf_code: ETF 代码
            
        Returns:
            VeighNa TickData 对象
        """
        if not VEQNA_AVAILABLE:
            return None
        
        try:
            tick = TickData(
                symbol=etf_code,
                exchange=Exchange.SZSE,
                datetime=datetime.now(),
                name="创业板 ETF",
                last_price=price_data.get('price', 0),
                open_price=price_data.get('open', 0),
                high_price=price_data.get('high', 0),
                low_price=price_data.get('low', 0),
                pre_close=price_data.get('pre_close', 0),
                volume=price_data.get('volume', 0),
                turnover=price_data.get('turnover', 0),
                open_interest=0,  # ETF 无持仓量
                bid_price_1=price_data.get('bid_price_1', 0),
                ask_price_1=price_data.get('ask_price_1', 0),
                gateway_name="sina"
            )
            
            logger.debug(f"ETF Tick 数据转换成功：{etf_code}")
            return tick
            
        except Exception as e:
            logger.error(f"ETF Tick 数据转换失败：{e}")
            return None
    
    def convert_option_tick(self, price_data: Dict, contract_info: Dict) -> Optional[TickData]:
        """
        转换期权实时价格为 VeighNa TickData 格式
        
        Args:
            price_data: 价格数据字典
            contract_info: 合约信息字典
            
        Returns:
            VeighNa TickData 对象
        """
        if not VEQNA_AVAILABLE:
            return None
        
        try:
            ts_code = price_data.get('ts_code', contract_info.get('ts_code', ''))
            
            tick = TickData(
                symbol=ts_code.replace('.SZSE', '').replace('.SHSE', ''),
                exchange=Exchange.SZSE if '.SZSE' in ts_code else Exchange.SHSE,
                datetime=datetime.now(),
                name=contract_info.get('name', ''),
                last_price=price_data.get('last_price', 0),
                open_price=price_data.get('open_price', 0),
                high_price=price_data.get('high_price', 0),
                low_price=price_data.get('low_price', 0),
                pre_close=price_data.get('pre_close', 0),
                volume=price_data.get('volume', 0),
                turnover=price_data.get('turnover', 0),
                open_interest=price_data.get('open_interest', 0),
                bid_price_1=price_data.get('bid_price', 0),
                ask_price_1=price_data.get('ask_price', 0),
                gateway_name="sina"
            )
            
            logger.debug(f"期权 Tick 数据转换成功：{ts_code}")
            return tick
            
        except Exception as e:
            logger.error(f"期权 Tick 数据转换失败：{e}")
            return None
    
    def convert_to_bar(self, ticks: List[TickData], interval: str = "1m") -> Optional[BarData]:
        """
        将 Tick 数据转换为 K 线数据
        
        Args:
            ticks: Tick 数据列表
            interval: K 线周期
            
        Returns:
            VeighNa BarData 对象
        """
        if not VEQNA_AVAILABLE or not ticks:
            return None
        
        try:
            # 使用第一个 tick 的信息
            first_tick = ticks[0]
            last_tick = ticks[-1]
            
            bar = BarData(
                symbol=first_tick.symbol,
                exchange=first_tick.exchange,
                datetime=first_tick.datetime,
                interval=interval,
                open_price=first_tick.last_price,
                high_price=max(t.last_price for t in ticks),
                low_price=min(t.last_price for t in ticks),
                close_price=last_tick.last_price,
                volume=sum(t.volume for t in ticks),
                turnover=sum(t.turnover for t in ticks),
                open_interest=last_tick.open_interest,
                gateway_name="sina"
            )
            
            logger.debug(f"K 线数据转换成功：{first_tick.symbol}")
            return bar
            
        except Exception as e:
            logger.error(f"K 线数据转换失败：{e}")
            return None


class ETFOptionCollector:
    """创业板 ETF 期权数据采集器（v4.0 - 新浪优先）"""
    
    def __init__(self, ts_token: str):
        # 数据源
        self.sina = SinaOptionAPI()
        self.pricer = OptionPricingEngine()
        self.converter = VeighNaDataConverter()
        
        # Tushare 配置（备用）
        ts.set_token(ts_token)
        self.pro = ts.pro_api()
        
        # VeighNa 数据库
        if VEQNA_AVAILABLE:
            try:
                self.vnpy_db = get_database()
                logger.info("VeighNa 数据库已连接")
            except Exception as e:
                logger.warning(f"VeighNa 数据库连接失败：{e}")
                self.vnpy_db = None
        else:
            self.vnpy_db = None
        
        # 配置
        self.etf_code = "159915"
        self.etf_name = "创业板 ETF"
        
        # 缓存
        self.etf_price_cache = None
        self.contract_cache = {}
        self.option_chain_cache = None
        self.last_etf_update = None
        self.iv_cache = {}  # 缓存各合约的隐含波动率
        
        # 限流控制
        self.akshare_last_call = None
        self.tushare_last_call = None
        
        # 统计
        self.sina_success_count = 0
        self.sina_fail_count = 0
        
        # 数据存储
        self.tick_buffer = []  # Tick 数据缓存（用于生成 K 线）
        
        logger.info("采集器初始化完成（新浪优先模式）")
    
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
    
    def _rate_limit_wait(self, last_call: Optional[datetime], 
                        min_interval: float) -> float:
        """限流等待"""
        if last_call is None:
            return 0
        elapsed = (datetime.now() - last_call).total_seconds()
        if elapsed < min_interval:
            return min_interval - elapsed
        return 0
    
    def get_etf_price(self) -> Optional[float]:
        """获取 ETF 实时价格（新浪直接请求，休市时段用昨收价兜底）"""
        price_data = self.get_etf_price_data()
        if price_data:
            return price_data.get('price')
        return None

    def get_etf_price_data(self) -> Optional[Dict]:
        """
        获取 ETF 完整价格数据字典（含实时价格、昨收价、涨跌等），用于存入 VeighNa TickDB
        """
        try:
            symbol = f"sz{self.etf_code}"
            url = f"https://hq.sinajs.cn/list={symbol}"
            headers = {"Referer": "https://stock.finance.sina.com.cn/",
                       "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
            response = requests.get(url, headers=headers, timeout=5)
            if response.status_code == 200 and '=' in response.text:
                raw = response.text.split('=')[1].strip('"').split(',')
                if len(raw) > 3:
                    last_price = float(raw[3])
                    prev_close = float(raw[2]) if len(raw) > 2 else 0.0
                    open_price = float(raw[1]) if len(raw) > 1 else 0.0
                    high_price = float(raw[4]) if len(raw) > 4 else 0.0
                    low_price = float(raw[5]) if len(raw) > 5 else 0.0
                    volume = float(raw[8]) if len(raw) > 8 else 0.0
                    # 休市时段最新价为0，用昨收价兜底
                    if last_price == 0:
                        last_price = prev_close
                    self.etf_price_cache = last_price
                    self.last_etf_update = datetime.now()
                    self.sina_success_count += 1
                    # 更新 SinaAPI 的 last_call，避免后续请求被不必要地限流
                    self.sina.last_call = datetime.now()
                    logger.info(f"新浪 ETF 价格：{self.etf_code} = {last_price:.3f} 元")
                    return {
                        'price': last_price,
                        'pre_close': prev_close,
                        'open': open_price,
                        'high': high_price,
                        'low': low_price,
                        'volume': volume,
                    }
        except Exception as e:
            logger.debug(f"新浪 ETF 价格获取失败：{e}")

        # AKShare 备用
        logger.warning("新浪获取 ETF 价格失败，使用 AKShare 备用...")
        self.sina_fail_count += 1
        wait_time = self._rate_limit_wait(self.akshare_last_call, 60.0)
        if wait_time > 0:
            time_module.sleep(wait_time)
        try:
            df = ak.fund_etf_spot_em()
            row = df[df['代码'] == self.etf_code]
            if not row.empty:
                last_price = float(row.iloc[0]['最新价'])
                self.etf_price_cache = last_price
                self.last_etf_update = datetime.now()
                self.akshare_last_call = datetime.now()
                logger.info(f"AKShare ETF 价格：{last_price:.3f} 元")
                return {
                    'price': last_price,
                    'pre_close': last_price,
                    'open': 0.0,
                    'high': 0.0,
                    'low': 0.0,
                    'volume': 0.0,
                }
            else:
                logger.error("AKShare 也未找到 ETF 价格数据")
                return None
        except Exception as e:
            logger.error(f"AKShare 获取 ETF 价格失败：{e}")
            return None
    
    def get_option_chain_sina(self) -> Optional[List[Dict]]:
        """
        从 AKShare 获取期权合约链（新浪接口已废弃）
        
        Returns:
            合约列表
        """
        logger.info("从 AKShare 获取期权合约链...")
        option_chain = self.sina.get_option_chain(self.etf_code)
        
        if option_chain:
            self.option_chain_cache = option_chain
            
            # 缓存合约基本信息
            for contract in option_chain:
                ts_code = contract['ts_code']  # AKShare 返回的已经是完整代码
                self.contract_cache[ts_code] = {
                    'info': {
                        'ts_code': ts_code,
                        'name': contract['name'],
                        'strike_price': contract['strike_price'],
                        'exp_date': contract['exp_date'],
                        'call_or_put': 'C' if contract['option_type'] == 'call' else 'P'
                    },
                    'time': datetime.now(),
                    'source': contract.get('source', 'akshare')
                }
            
            logger.info(f"AKShare 期权合约链：{len(option_chain)} 个合约")
            return option_chain
        
        return None
    
    def get_contract_info(self, ts_code: str) -> Optional[Dict]:
        """
        获取合约基本信息（新浪优先，Tushare 备用）
        """
        # 标准化 ts_code：去除 .SZSE/.SHSE 后缀以便缓存查找
        ts_code_raw = ts_code.replace('.SZSE', '').replace('.SHSE', '')

        # 1. 检查期权合约链缓存
        if self.option_chain_cache:
            for contract in self.option_chain_cache:
                code = f"{contract['ts_code']}".replace('.SZSE', '').replace('.SHSE', '')
                if code == ts_code_raw or f"{contract['ts_code']}.SZSE" == ts_code or f"{contract['ts_code']}.SHSE" == ts_code:
                    logger.debug(f"从期权链缓存获取：{ts_code}")
                    return {
                        'ts_code': ts_code,
                        'name': contract['name'],
                        'strike_price': contract['strike_price'],
                        'exp_date': contract['exp_date'],
                        'call_or_put': 'C' if contract['option_type'] == 'call' else 'P',
                        'source': 'sina'
                    }

        # 2. 检查内存缓存
        if ts_code_raw in self.contract_cache:
            cached = self.contract_cache[ts_code_raw]
            if (datetime.now() - cached['time']).total_seconds() < 86400:
                logger.debug(f"使用内存缓存：{ts_code}")
                return cached['info']

        # 3. 检查文件缓存（使用标准化名称）
        cache_file = f"cache/contract_{ts_code_raw.replace('.', '_')}.json"
        os.makedirs('cache', exist_ok=True)
        
        if os.path.exists(cache_file):
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    cached = json.load(f)
                cache_time = datetime.strptime(cached['cache_time'], '%Y-%m-%d')
                today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
                
                if cache_time >= today:
                    logger.info(f"使用文件缓存：{ts_code}")
                    self.contract_cache[ts_code] = {
                        'info': cached['info'],
                        'time': datetime.now()
                    }
                    return cached['info']
            except Exception as e:
                logger.debug(f"读取缓存文件失败：{e}")
        
        # 4. 使用 Tushare 备用
        logger.warning(f"新浪和缓存都未找到，使用 Tushare 备用：{ts_code}")

        # Tushare 限流
        wait_time = self._rate_limit_wait(self.tushare_last_call, 60.0)
        if wait_time > 0:
            time_module.sleep(wait_time)

        try:
            # Tushare 需要不带交易所后缀的代码
            basic = self.pro.opt_basic(ts_code=ts_code_raw)

            if not basic.empty:
                row = basic.iloc[0]
                info = {
                    'ts_code': ts_code,
                    'name': row.get('name', ''),
                    'strike_price': float(row.get('strike_price', 0)),
                    'exp_date': row.get('exp_date', ''),
                    'call_or_put': row.get('call_or_put', ''),
                    'list_date': row.get('list_date', ''),
                    'source': 'tushare'
                }

                self.contract_cache[ts_code_raw] = {
                    'info': info,
                    'time': datetime.now()
                }
                self.tushare_last_call = datetime.now()

                # 保存到文件
                try:
                    cache_data = {
                        'cache_time': datetime.now().strftime('%Y-%m-%d'),
                        'info': info
                    }
                    with open(cache_file, 'w', encoding='utf-8') as f:
                        json.dump(cache_data, f, ensure_ascii=False, indent=2)
                except Exception as e:
                    logger.warning(f"保存缓存文件失败：{e}")

                logger.info(f"Tushare 合约信息：{ts_code} - 行权价{info['strike_price']}")
                return info
            else:
                logger.error(f"Tushare 也未找到合约：{ts_code}")
                return None
                
        except Exception as e:
            logger.error(f"Tushare 获取合约信息失败：{e}")
            return None
    
    def get_option_realtime_price(self, ts_code: str, etf_price_data: Optional[Dict] = None) -> Optional[Dict]:
        """
        获取期权实时价格（新浪优先，理论定价备用）

        Args:
            ts_code: 合约代码
            etf_price_data: ETF价格数据（可选，避免重复请求）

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
            # 获取合约信息（支持带或不带 .SZSE 后缀的 ts_code）
            ts_code_raw = ts_code.replace('.SZSE', '').replace('.SHSE', '')
            contract_info = self.contract_cache.get(ts_code_raw, {}).get('info', {})
            if not contract_info:
                contract_info = self.contract_cache.get(ts_code, {}).get('info', {})
            if not contract_info:
                logger.error(f"未找到合约信息：{ts_code}")
                return None
            
            # 获取实时 ETF 价格（优先复用已传入的数据）
            if etf_price_data is not None:
                etf_price = etf_price_data.get('price')
            else:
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
    
    def estimate_option_price(self, ts_code: str,
                             use_market_price: bool = True,
                             etf_price_data: Optional[Dict] = None) -> Optional[Dict]:
        """
        估算期权价格（优先使用市场实时价格）

        Args:
            ts_code: 合约代码
            use_market_price: 是否优先使用市场实时价格
            etf_price_data: ETF价格数据字典（可选，避免重复请求）

        Returns:
            定价结果
        """
        try:
            # 1. 获取 ETF 实时价格（优先复用已传入的数据）
            if etf_price_data is not None:
                F = etf_price_data.get('price')
            else:
                F = self.get_etf_price()
            if F is None:
                logger.error("无法获取 ETF 价格")
                return None
            
            # 2. 获取合约信息
            info = self.get_contract_info(ts_code)
            if info is None:
                return None
            
            K = info['strike_price']
            expiry = info['exp_date']
            flag = 'c' if info['call_or_put'] == 'C' else 'p'
            
            # 3. 计算到期时间
            try:
                expiry_date = datetime.strptime(expiry, '%Y%m%d')
                t = (expiry_date - datetime.now()).days / 365.0
                if t <= 0:
                    logger.warning(f"合约已到期：{ts_code}")
                    return None
            except Exception as e:
                logger.error(f"到期日解析失败：{e}")
                return None
            
            # 4. 获取市场实时价格（新浪）
            market_price = None
            if use_market_price:
                market_data = self.get_option_realtime_price(ts_code, etf_price_data=etf_price_data)
                if market_data:
                    market_price = market_data['last_price']
                    logger.info(f"新浪市场报价：{ts_code} = {market_price:.4f} 元")
            
            # 5. 确定波动率
            if market_price and market_price > 0:
                # 从市场价格反推 IV
                sigma = self.pricer.implied_volatility(market_price, F, K, t, flag)
                if not np.isnan(sigma):
                    logger.info(f"从市场价反推 IV: {sigma*100:.2f}%")
                    # 更新 IV 缓存
                    self.update_iv_cache(ts_code, sigma)
                else:
                    sigma = 0.35
            else:
                # 使用默认波动率或缓存的 IV
                sigma = self.iv_cache.get(ts_code, 0.35)
            
            # 6. 计算理论价格
            theoretical_price = self.pricer.black_price(flag, F, K, t, sigma)
            
            # 7. 计算希腊字母
            greeks = self.pricer.calculate_greeks(flag, F, K, t, sigma)
            
            # 8. 返回结果
            result = {
                'ts_code': ts_code,
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'etf_price': F,
                'strike_price': K,
                'expiry_date': expiry,
                'option_type': 'call' if flag == 'c' else 'put',
                'sigma': sigma,
                'theoretical_price': theoretical_price,
                'market_price': market_price,
                'price_deviation': abs(theoretical_price - market_price) / market_price * 100 if market_price else None,
                'greeks': greeks,
                'moneyness': np.log(K / F),
                'data_source': 'sina' if market_price else 'theoretical'
            }
            
            logger.info(
                f"定价完成：{ts_code} 理论价={theoretical_price:.4f}元, "
                f"市场价={market_price:.4f}元，IV={sigma*100:.2f}%, Delta={greeks['delta']:.4f}"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"期权定价失败：{e}")
            import traceback
            traceback.print_exc()
            return None
    
    def get_daily_report(self) -> Dict:
        """获取每日统计报告"""
        return {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'etf_price': self.etf_price_cache,
            'sina_stats': {
                'success': self.sina_success_count,
                'fail': self.sina_fail_count,
                'success_rate': self.sina_success_count / (self.sina_success_count + self.sina_fail_count) * 100 if (self.sina_success_count + self.sina_fail_count) > 0 else 0
            },
            'cached_contracts': len(self.contract_cache)
        }

    def _get_current_period(self) -> str:
        """获取当前时间段类型"""
        now = datetime.now().time()
        if time(9, 30) <= now <= time(11, 30):
            return 'trading_am'
        elif time(11, 30) < now < time(13, 0):
            return 'lunch_break'
        elif time(13, 0) <= now <= time(15, 0):
            return 'trading_pm'
        elif now < time(9, 30):
            return 'pre_market'
        else:
            return 'after_market'

    def should_skip_collection(self) -> tuple[bool, str]:
        """判断是否应该跳过本次采集"""
        period = self._get_current_period()
        if period == 'lunch_break':
            return True, "午休时间（11:30-13:00）"
        elif period == 'pre_market':
            return True, "盘前时间（未到 9:30）"
        elif period == 'after_market':
            return True, "盘后时间（已过 15:00）"
        return False, "交易时间"

    def save_to_veighna(self, tick_data: TickData):
        """
        保存数据到 VeighNa 数据库
        """
        if not VEQNA_AVAILABLE or self.vnpy_db is None:
            logger.debug("VeighNa 不可用，跳过数据库存储")
            return False
        try:
            self.vnpy_db.save_tick_data([tick_data])
            logger.debug(f"VeighNa 保存成功：{tick_data.symbol} {tick_data.datetime}")
            return True
        except Exception as e:
            logger.error(f"VeighNa 保存失败：{e}")
            return False

    def save_to_file(self, data: Dict, filename: str):
        """保存数据到文件"""
        try:
            os.makedirs('data', exist_ok=True)
            with open(f'data/{filename}', 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            logger.debug(f"数据已保存到：{filename}")
        except Exception as e:
            logger.error(f"保存文件失败：{e}")

    def process_and_save(self, result: Dict):
        """
        处理并保存数据（VeighNa + 文件）
        """
        if VEQNA_AVAILABLE:
            try:
                ts_code_raw = result['ts_code'].replace('.SZSE', '').replace('.SHSE', '')
                contract_info = self.contract_cache.get(ts_code_raw, {}).get('info', {})
                price_data = {
                    'ts_code': result['ts_code'],
                    'last_price': result.get('market_price', result['theoretical_price']),
                    'bid_price': result.get('bid_price', 0),
                    'ask_price': result.get('ask_price', 0),
                    'volume': result.get('volume', 0),
                    'open_interest': result.get('open_interest', 0),
                }
                tick = self.converter.convert_option_tick(price_data, contract_info)
                if tick:
                    self.save_to_veighna(tick)
                    self.tick_buffer.append(tick)
                    if len(self.tick_buffer) >= 60:
                        bar = self.converter.convert_to_bar(self.tick_buffer, "1m")
                        if bar:
                            self.vnpy_db.save_bar_data([bar])
                            logger.debug(f"VeighNa K 线保存成功：{bar.symbol}")
                        self.tick_buffer = []
            except Exception as e:
                logger.error(f"VeighNa 数据处理失败：{e}")


def main():
    """主函数"""
    logger.info("="*80)
    logger.info("创业板 ETF 期权数据采集系统 v4.0（新浪优先）")
    logger.info("="*80)
    
    # 配置
    TS_TOKEN = '8285729a66e312ad951f53eae4c203aeb219864ea231b4d9b89014d1'
    
    # 创建采集器
    collector = ETFOptionCollector(TS_TOKEN)
    
    # 首次获取期权合约链
    logger.info("\n首次获取期权合约链...")
    option_chain = collector.get_option_chain_sina()
    
    if option_chain:
        logger.info(f"获取到 {len(option_chain)} 个合约")
        
        # 显示前 10 个
        logger.info("\n前 10 个合约:")
        for i, contract in enumerate(option_chain[:10], 1):
            logger.info(
                f"  {i}. {contract['name']:20s} "
                f"行权价:{contract['strike_price']:.3f} "
                f"类型:{contract['option_type']:4s} "
                f"价格:{contract['last_price']:.4f}"
            )
    else:
        logger.warning("无法获取期权合约链，使用预设合约列表")
        option_chain = []
    
    # 目标合约（从合约链中提取或预设）
    if option_chain:
        target_contracts = [f"{c['ts_code']}.SZSE" for c in option_chain[:20]]
    else:
        target_contracts = [
            '10007478.SZSE', '10007479.SZSE', '10007480.SZSE',
            '10007484.SZSE', '10007485.SZSE', '10007486.SZSE',
        ]
    
    # 主循环
    logger.info(f"\n开始数据采集（{len(target_contracts)} 个合约）...")
    logger.info("数据源优先级：新浪 > AKShare/Tushare（备用）")
    logger.info("采集频率：1 次/分钟（高风险时段 2 次/分钟）")
    logger.info("数据存储：VeighNa 数据库 + JSON 文件\n")
    
    iteration = 0
    
    try:
        while True:
            iteration += 1
            current_time_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            # 检查是否应该跳过采集（调试模式：暂时强制采集）
            should_skip, skip_reason = collector.should_skip_collection()
            if should_skip and os.environ.get('FORCE_COLLECT') != '1':
                logger.info(f"⏸️ 跳过采集 - {skip_reason} [{current_time_str}]")
                # 等待 1 分钟后再次检查
                time_module.sleep(60)
                continue
            
            logger.info(f"\n{'='*60}")
            logger.info(f"第{iteration}次采集 - {current_time_str}")
            logger.info(f"{'='*60}")
            
            # 1. 获取 ETF 完整价格数据并存入 VeighNa
            etf_price_data = collector.get_etf_price_data()
            if etf_price_data is None:
                logger.error("ETF 价格获取失败，跳过本次循环")
                time_module.sleep(60)
                continue
            etf_price = etf_price_data['price']

            # 存入 ETF Tick 到 VeighNa 数据库
            if VEQNA_AVAILABLE and collector.vnpy_db is not None:
                etf_tick = collector.converter.convert_etf_tick(etf_price_data)
                if etf_tick:
                    collector.save_to_veighna(etf_tick)
                    logger.info(f"VeighNa ETF Tick已保存：{collector.etf_code} = {etf_price:.3f}")
            
            # 2. 对每个合约进行定价（复用已获取的 ETF 价格数据）
            results = []
            for ts_code in target_contracts:
                logger.debug(f"处理合约：{ts_code}")
                result = collector.estimate_option_price(ts_code, use_market_price=True, etf_price_data=etf_price_data)
                if result:
                    results.append(result)
                    
                    # 处理并保存（VeighNa + 文件）
                    collector.process_and_save(result)
                    
                    # 显示关键信息
                    price_info = f"理论:{result['theoretical_price']:.4f}"
                    if result['market_price']:
                        price_info += f", 市场:{result['market_price']:.4f}"
                        if result['price_deviation']:
                            price_info += f", 偏差:{result['price_deviation']:.1f}%"
                    
                    logger.info(
                        f"  {result['option_type']:4s} K={result['strike_price']:.3f} "
                        f"{price_info} IV={result['sigma']*100:.1f}% Δ={result['greeks']['delta']:.3f}"
                    )
            
            # 3. 保存汇总数据到文件
            if results:
                os.makedirs('data', exist_ok=True)
                
                # 详细数据（每次采集）
                filename = f"data/option_prices_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                collector.save_to_file({
                    'etf_price': etf_price,
                    'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'iteration': iteration,
                    'contracts': results
                }, filename)
                
                # 最新数据（用于实时查看）
                collector.save_to_file({
                    'etf_price': etf_price,
                    'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'contracts': results
                }, 'data/latest.json')
                
                logger.debug(f"数据已保存到 {len(results)} 个合约数据")
            
            # 4. 显示统计
            if iteration % 10 == 0:
                report = collector.get_daily_report()
                logger.info(f"\n统计报告:")
                logger.info(f"  ETF 价格：{report['etf_price']:.3f} 元")
                logger.info(f"  新浪成功率：{report['sina_stats']['success_rate']:.1f}%")
                logger.info(f"  缓存合约数：{report['cached_contracts']}")
                if VEQNA_AVAILABLE:
                    logger.info(f"  VeighNa 数据库：已启用")
                else:
                    logger.info(f"  VeighNa 数据库：未启用（使用 JSON 存储）")
            
            # 5. 等待下一分钟（自动限流）
            logger.debug(f"等待下一轮采集...")
            # 不需要手动 sleep，_rate_limit 会自动控制
            
    except KeyboardInterrupt:
        logger.info("\n\n用户中断，程序退出")
        
        # 显示最终统计
        report = collector.get_daily_report()
        logger.info(f"\n最终统计:")
        logger.info(f"  新浪成功：{report['sina_stats']['success']} 次")
        logger.info(f"  新浪失败：{report['sina_stats']['fail']} 次")
        logger.info(f"  成功率：{report['sina_stats']['success_rate']:.1f}%")
    except Exception as e:
        logger.error(f"程序异常：{e}")
        import traceback
        traceback.print_exc()
    
    logger.info("="*80)
    logger.info("程序结束")
    logger.info("="*80)


if __name__ == "__main__":
    main()
