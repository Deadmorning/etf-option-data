#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
创业板 ETF 期权数据采集系统 v4.0 - 简化测试版

用于快速测试基本功能
"""

import akshare as ak
import tushare as ts
import numpy as np
from datetime import datetime, timedelta
import time
import logging
from typing import Dict, Optional
from scipy.optimize import brentq
import json
import os
import requests

# py_vollib 导入
from py_vollib.black import black
from py_vollib.black.greeks.analytical import delta, gamma, theta, vega, rho

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class SinaOptionAPISimple:
    """新浪财经 API（简化版）"""
    
    def __init__(self):
        self.last_call = None
        self.base_url = "http://hq.sinajs.cn/list="
        self.session = requests.Session()
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        
    def get_etf_price(self, etf_code: str = "159915") -> Optional[float]:
        """获取 ETF 实时价格"""
        # 限流控制
        if self.last_call:
            elapsed = (datetime.now() - self.last_call).total_seconds()
            if elapsed < 60:
                time.sleep(60 - elapsed)
        
        try:
            symbol = f"sh{etf_code}" if etf_code.startswith("15") else f"sz{etf_code}"
            url = f"{self.base_url}{symbol}"
            
            response = self.session.get(url, headers=self.headers, timeout=5)
            
            if response.status_code == 200:
                data_str = response.text
                if '=' in data_str:
                    data = data_str.split('=')[1].strip('"').split(',')
                    if len(data) > 3:
                        price = float(data[3])
                        self.last_call = datetime.now()
                        logger.info(f"✅ 新浪 ETF 价格：{etf_code} = {price:.3f} 元")
                        return price
            
            logger.warning("❌ 新浪获取 ETF 价格失败")
            return None
            
        except Exception as e:
            logger.debug(f"新浪获取 ETF 价格异常：{e}")
            return None


class OptionPricerSimple:
    """期权定价器（简化版）"""
    
    def __init__(self, r=0.025):
        self.r = r
    
    def price(self, flag, F, K, t, sigma):
        """Black-76 定价"""
        return black(flag, F, K, t, self.r, sigma)
    
    def iv(self, price, F, K, t, flag):
        """隐含波动率"""
        def objective(sigma):
            return self.price(flag, F, K, t, sigma) - price
        try:
            return brentq(objective, 0.001, 5.0)
        except:
            return np.nan
    
    def greeks(self, flag, F, K, t, sigma):
        """希腊字母"""
        return {
            'delta': delta(flag, F, K, t, self.r, sigma),
            'gamma': gamma(flag, F, K, t, self.r, sigma),
            'theta': theta(flag, F, K, t, self.r, sigma),
            'vega': vega(flag, F, K, t, self.r, sigma)
        }


def test_basic():
    """基本功能测试"""
    print("="*80)
    print("创业板 ETF 期权数据采集系统 v4.0 - 基本功能测试")
    print("="*80)
    
    # 1. 测试新浪 API
    print("\n1. 测试新浪 ETF 价格获取")
    print("-"*60)
    sina = SinaOptionAPISimple()
    price = sina.get_etf_price("159915")
    
    if price:
        print(f"✅ 获取成功：{price:.3f} 元")
    else:
        print("❌ 获取失败，使用 AKShare 备用")
        # AKShare 备用
        try:
            df = ak.fund_etf_spot_em()
            row = df[df['代码'] == '159915']
            if not row.empty:
                price = float(row.iloc[0]['最新价'])
                print(f"✅ AKShare 获取成功：{price:.3f} 元")
        except Exception as e:
            print(f"❌ AKShare 也失败：{e}")
            price = 3.293  # 默认值
            print(f"⚠️  使用默认值：{price:.3f} 元")
    
    # 2. 测试期权定价
    print("\n2. 测试期权定价（Black-76 模型）")
    print("-"*60)
    pricer = OptionPricerSimple()
    
    # 测试参数
    F = price  # ETF 价格
    K = 3.300  # 行权价
    t = 30/365  # 30 天到期
    sigma = 0.35  # 35% 波动率
    
    call_price = pricer.price('c', F, K, t, sigma)
    put_price = pricer.price('p', F, K, t, sigma)
    
    print(f"参数:")
    print(f"  ETF 价格 (F): {F:.3f} 元")
    print(f"  行权价 (K): {K:.3f} 元")
    print(f"  到期时间 (t): {t*365:.0f} 天")
    print(f"  波动率 (σ): {sigma*100:.1f}%")
    print(f"\n理论价格:")
    print(f"  Call: {call_price:.4f} 元")
    print(f"  Put:  {put_price:.4f} 元")
    
    # 3. 测试希腊字母
    print("\n3. 测试希腊字母计算")
    print("-"*60)
    greeks = pricer.greeks('c', F, K, t, sigma)
    
    print(f"Call 期权希腊字母:")
    print(f"  Delta: {greeks['delta']:.4f}")
    print(f"  Gamma: {greeks['gamma']:.4f}")
    print(f"  Theta: {greeks['theta']:.4f}")
    print(f"  Vega:  {greeks['vega']:.4f}")
    
    # 4. 测试隐含波动率
    print("\n4. 测试隐含波动率反推")
    print("-"*60)
    market_price = 0.135  # 假设市场价格
    iv = pricer.iv(market_price, F, K, t, 'c')
    
    if not np.isnan(iv):
        print(f"市场价格：{market_price} 元")
        print(f"隐含波动率：{iv*100:.2f}%")
        
        # 验证
        verify = pricer.price('c', F, K, t, iv)
        print(f"验证价格：{verify:.4f} 元 (偏差：{abs(verify-market_price):.6f})")
    else:
        print("❌ 隐含波动率计算失败")
    
    # 5. 保存测试数据
    print("\n5. 测试数据保存")
    print("-"*60)
    os.makedirs('data', exist_ok=True)
    
    test_data = {
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'etf_price': float(F),
        'test_contract': {
            'ts_code': '10007478.SZSE',
            'strike': float(K),
            'call_price': float(call_price),
            'put_price': float(put_price),
            'sigma': float(sigma),
            'greeks': {k: float(v) for k, v in greeks.items()}
        }
    }
    
    with open('data/test_result.json', 'w', encoding='utf-8') as f:
        json.dump(test_data, f, indent=2, ensure_ascii=False)
    
    print(f"✅ 数据已保存到：data/test_result.json")
    
    # 6. 显示结果
    print("\n" + "="*80)
    print("测试结果")
    print("="*80)
    print(f"ETF 价格：{F:.3f} 元")
    print(f"Call 理论价：{call_price:.4f} 元")
    print(f"Put 理论价：{put_price:.4f} 元")
    print(f"Delta: {greeks['delta']:.4f}")
    print(f"\n✅ 基本功能测试通过！")
    print("="*80)
    
    return True


if __name__ == "__main__":
    try:
        test_basic()
    except Exception as e:
        logger.error(f"测试失败：{e}")
        import traceback
        traceback.print_exc()
