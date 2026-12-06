import os, shutil, certifi

ca_dest = certifi.where()
if os.name == "nt":
    ca_dest = r"C:\Users\Public\cacert.pem"
    if not os.path.exists(ca_dest):
        shutil.copy(certifi.where(), ca_dest)
    certifi.where = lambda: ca_dest
    os.environ["CURL_CA_BUNDLE"] = ca_dest
    os.environ["SSL_CERT_FILE"] = ca_dest

import requests
import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime, timedelta

# 1. 페이지 기본 설정
st.set_page_config(page_title="나만의 오픈북 차트", layout="wide")
st.title("📈 나만의 세력 평단 & 표준편차 분석기")

# 2. 한글 종목명 -> 야후 파이낸스 티커 자동 변환 함수
US_ALIAS = {
    "엔비디아": "NVDA", "마이크론": "MU", "테슬라": "TSLA",
    "애플": "AAPL", "마이크로소프트": "MSFT", "아마존": "AMZN",
    "구글": "GOOGL", "알파벳": "GOOGL", "메타": "META",
    "AMD": "AMD", "인텔": "INTC", "브로드컴": "AVGO", "TSMC": "TSM"
}

@st.cache_data(ttl=3600)
def resolve_ticker(user_input):
    q = user_input.strip()
    if not q:
        return "", ""
    if q in US_ALIAS:
        return US_ALIAS[q], f"{q} ({US_ALIAS[q]})"
    if q.isascii():
        if q.isdigit() and len(q) == 6:
            return f"{q}.KS", q
        return q.upper(), q.upper()
    try:
        url = f"https://ac.stock.naver.com/ac?q={q}&target=stock"
        res = requests.get(url, timeout=5, verify=ca_dest).json()
        for item in res.get("items", []):
            code = item.get("code", "")
            name = item.get("name", "")
            market = item.get("typeCode", "")
            if market == "KOSPI":
                return f"{code}.KS", f"{name} ({code}.KS)"
            elif market == "KOSDAQ":
                return f"{code}.KQ", f"{name} ({code}.KQ)"
    except Exception:
        pass
    return q, q

# 3. 왼쪽 사이드바 (종목, 봉 단위, 다중 파동 설정)
st.sidebar.header("⚙️ 차트 설정")

raw_input = st.sidebar.text_input(
    "종목명 또는 티커 입력",
    value="SK하이닉스",
    help="예: SK하이닉스, 삼성전자, 에코프로비엠, 엔비디아, 마이크론, NVDA"
)
ticker, display_name = resolve_ticker(raw_input)

interval_map = {
    "1분봉": "1m",
    "3분봉": "3m",
    "5분봉": "5m",
    "15분봉": "15m",
    "60분봉": "60m",
    "일봉": "1d",
    "주봉": "1wk",
    "월봉": "1mo"
}
selected_label = st.sidebar.selectbox("봉 단위", options=list(interval_map.keys()), index=5)
interval = interval_map[selected_label]
is_intraday = interval in ["1m", "3m", "5m", "15m", "60m"]

# 봉 단위에 따라 조회 기간 자동 제한
if interval in ["1m", "3m"]:
    period_options = ["1d", "5d"]
    default_p_idx = 1
elif interval in ["5m", "15m"]:
    period_options = ["1d", "5d", "1mo"]
    default_p_idx = 1
elif interval == "60m":
    period_options = ["5d", "1mo", "3mo", "6mo", "1y"]
    default_p_idx = 1
else:
    period_options = ["6mo", "1y", "2y", "3y", "5y", "10y", "max"]
    default_p_idx = 2

period = st.sidebar.selectbox("조회 기간", options=period_options, index=default_p_idx)

st.sidebar.markdown("---")
st.sidebar.subheader("🎯 파동 시작일 설정 (최대 3개)")

waves = []

# 파동 1 (기본 활성화 - 노란색)
with st.sidebar.expander("🟡 파동 1 (메인)", expanded=True):
    w1_date = st.date_input("시작일 1", value=datetime.today() - timedelta(days=365), key="w1_d")
    w1_std1 = st.checkbox("±1 표준편차", value=True, key="w1_s1")
    w1_std2 = st.checkbox("±2 표준편차", value=True, key="w1_s2")
    waves.append({"name": "파동1", "date": w1_date, "std1": w1_std1, "std2": w1_std2,
                  "color": "#FFD700", "std1_color": "rgba(0, 191, 255, 0.8)", "std2_color": "rgba(255, 99, 71, 0.7)"})

# 파동 2 (선택 - 초록색)
with st.sidebar.expander("🟢 파동 2 (추가)", expanded=False):
    w2_on = st.checkbox("파동 2 표시", value=False, key="w2_on")
    w2_date = st.date_input("시작일 2", value=datetime.today() - timedelta(days=180), key="w2_d")
    w2_std1 = st.checkbox("±1 표준편차", value=False, key="w2_s1")
    w2_std2 = st.checkbox("±2 표준편차", value=False, key="w2_s2")
    if w2_on:
        waves.append({"name": "파동2", "date": w2_date, "std1": w2_std1, "std2": w2_std2,
                      "color": "#00E676", "std1_color": "rgba(0, 230, 118, 0.55)", "std2_color": "rgba(0, 230, 118, 0.35)"})

# 파동 3 (선택 - 보라색)
with st.sidebar.expander("🟣 파동 3 (추가)", expanded=False):
    w3_on = st.checkbox("파동 3 표시", value=False, key="w3_on")
    w3_date = st.date_input("시작일 3", value=datetime.today() - timedelta(days=60), key="w3_d")
    w3_std1 = st.checkbox("±1 표준편차", value=False, key="w3_s1")
    w3_std2 = st.checkbox("±2 표준편차", value=False, key="w3_s2")
    if w3_on:
        waves.append({"name": "파동3", "date": w3_date, "std1": w3_std1, "std2": w3_std2,
                      "color": "#E040FB", "std1_color": "rgba(224, 64, 251, 0.55)", "std2_color": "rgba(224, 64, 251, 0.35)"})

# 4. 주가 데이터 불러오기 (3분봉 자동 생성 포함)
@st.cache_data(ttl=60)
def load_data(symbol, period, interval):
    fetch_interval = "1m" if interval == "3m" else interval
    df = yf.Ticker(symbol).history(period=period, interval=fetch_interval)
    if df.empty:
        return df
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    if df.index.tz is not None:
        df.index = df.index.tz_localize(None)
    if interval == "3m":
        df = df.resample("3min").agg({
            "Open": "first",
            "High": "max",
            "Low": "min",
            "Close": "last",
            "Volume": "sum"
        }).dropna()
    return df

df = load_data(ticker, period, interval)

if df.empty:
    st.error(f"'{raw_input}' 데이터를 불러올 수 없습니다. 종목명이나 조회 기간을 확인해 주세요.")
    st.stop()

st.caption(f"조회 종목: **{display_name}** | 봉 단위: **{selected_label}** ({period})")

# 5. 파동별 세력 평단 및 표준편차 계산 함수
def calc_anchored_vwap(df, start_date):
    sub = df[df.index >= pd.to_datetime(start_date)].copy()
    if sub.empty:
        return sub
    tp = (sub["High"] + sub["Low"] + sub["Close"]) / 3
    vol = sub["Volume"]
    cum_vol = vol.cumsum().replace(0, np.nan)
    cum_pv = (tp * vol).cumsum()
    vwap = cum_pv / cum_vol
    cum_p2v = ((tp ** 2) * vol).cumsum()
    variance = (cum_p2v / cum_vol) - (vwap ** 2)
    std = np.sqrt(np.maximum(variance, 0))
    sub["VWAP"] = vwap
    sub["STD1_UP"] = vwap + std
    sub["STD1_DN"] = vwap - std
    sub["STD2_UP"] = vwap + (std * 2)
    sub["STD2_DN"] = vwap - (std * 2)
    return sub.dropna(subset=["VWAP"])

# 6. 상단 핵심 지표 요약
curr_price = float(df["Close"].iloc[-1])
cols = st.columns(len(waves) + 1)
cols[0].metric("현재가", f"{curr_price:,.2f}")

# 7. 차트 그리기 (분봉일 때 빈 시간대 제거)
x_all = df.index.strftime("%m-%d %H:%M") if is_intraday else df.index

fig = go.Figure()

fig.add_trace(go.Candlestick(
    x=x_all, open=df["Open"], high=df["High"], low=df["Low"], close=df["Close"],
    name="주가", increasing_line_color="#ef5350", decreasing_line_color="#26a69a"
))

for idx, w in enumerate(waves):
    sub_df = calc_anchored_vwap(df, w["date"])
    if sub_df.empty:
        cols[idx + 1].metric(f"{w['name']} 평단", "기간 초과")
        continue

    curr_vwap = float(sub_df["VWAP"].iloc[-1])
    diff_pct = ((curr_price - curr_vwap) / curr_vwap) * 100
    cols[idx + 1].metric(f"{w['name']} 평단 ({w['date']})", f"{curr_vwap:,.2f}", f"{diff_pct:+.2f}%")

    x_sub = sub_df.index.strftime("%m-%d %H:%M") if is_intraday else sub_df.index

    fig.add_trace(go.Scatter(
        x=x_sub, y=sub_df["VWAP"], mode="lines",
        name=f"{w['name']} 평단", line=dict(color=w["color"], width=2.5)
    ))

    if w["std1"]:
        fig.add_trace(go.Scatter(
            x=x_sub, y=sub_df["STD1_UP"], mode="lines",
            name=f"{w['name']} +1σ", line=dict(color=w["std1_color"], width=1.4, dash="dot")
        ))
        fig.add_trace(go.Scatter(
            x=x_sub, y=sub_df["STD1_DN"], mode="lines",
            name=f"{w['name']} -1σ", line=dict(color=w["std1_color"], width=1.4, dash="dot")
        ))

    if w["std2"]:
        fig.add_trace(go.Scatter(
            x=x_sub, y=sub_df["STD2_UP"], mode="lines",
            name=f"{w['name']} +2σ", line=dict(color=w["std2_color"], width=1.2, dash="dash")
        ))
        fig.add_trace(go.Scatter(
            x=x_sub, y=sub_df["STD2_DN"], mode="lines",
            name=f"{w['name']} -2σ", line=dict(color=w["std2_color"], width=1.2, dash="dash")
        ))

fig.update_layout(
    template="plotly_dark",
    height=720,
    xaxis_rangeslider_visible=False,
    hovermode="x unified",
    margin=dict(l=20, r=20, t=30, b=20),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
)

if is_intraday:
    fig.update_xaxes(type="category", nticks=12)

st.plotly_chart(fig, use_container_width=True)
