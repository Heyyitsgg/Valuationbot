import sys
import warnings
import builtins

# --- THE TURNAROUND (Keep these for stability) ---
sys.modules['warnings'] = warnings
builtins.warnings = warnings
warnings.filterwarnings("ignore")

import yfinance as yf
import pandas as pd
import streamlit as st
import numpy as np

# --- 1. SETTINGS ---
st.set_page_config(page_title="Quant P&L Bot", layout="wide")
st.sidebar.title(" Strategy Settings")
ticker = st.sidebar.text_input("Ticker", value="AAPL").upper()
sma_period = st.sidebar.slider("Simple Moving Average Window", 10, 200, 50)
investment = st.sidebar.number_input("Starting Cash ($)", value=10000)
st.sidebar.text("The bot is a multi-factor model that risks capital when a stock is mathematically cheap relative to its 5-year trend (Value), confirmed by an upward price movement (Trend), and backed by accelerating short-term momentum (MACD).")
time_period = st.sidebar.selectbox("Analysis Horizon", ["1y", "2y", "5y", "10y"], index=2)
# --- 2. DATA ENGINE & SAFETY GATE ---
if ticker:
    try:
        stock = yf.Ticker(ticker)
        history = stock.history(period="5y")

        if history.empty:
            st.warning(f"⚠️ No data found for '{ticker}'. Check the symbol.")
        else:
         # --- BACKTEST LOGIC ---
            history['SMA'] = history['Close'].rolling(window=sma_period).mean()
            history['Daily_Ret'] = history['Close'].pct_change()
            
            # --- Linear Regression (Fair Value) ---
            # We create an index (0, 1, 2...) to represent time for the math
            y = history['Close'].values
            x = np.arange(len(y))
            slope, intercept = np.polyfit(x, y, 1)
            history['Regression_Line'] = slope * x + intercept

            # MACD Calculation
            exp1 = history['Close'].ewm(span=12, adjust=False).mean()
            exp2 = history['Close'].ewm(span=26, adjust=False).mean()
            history['MACD'] = exp1 - exp2
            history['Signal_Line'] = history['MACD'].ewm(span=9, adjust=False).mean()
            # --- 2. THE ALPHA-SEEKER STRATEGY ---
            # Condition 1: Price > SMA (Trend is up)
            # Condition 2: Price < Regression (Still a good value)
            # Condition 3: MACD > Signal Line (Momentum is bullish)
            history['Signal'] = (
                (history['Close'] > history['SMA']) & 
                (history['Close'] < history['Regression_Line']) &
                (history['MACD'] > history['Signal_Line'])
            ).astype(int).shift(1).fillna(0)

            # --- 3. P&L CALCULATIONS ---
            # Bot Strategy
            history['Strategy_Ret'] = history['Daily_Ret'] * history['Signal']
            history['Portfolio_Value'] = investment * (1 + history['Strategy_Ret']).cumprod()
            strategy_final_pnl = history['Portfolio_Value'].iloc[-1] - investment
            
            # Buy and Hold (Market)
            history['Buy_Hold_Value'] = investment * (1 + history['Daily_Ret']).cumprod()
            market_final_pnl = history['Buy_Hold_Value'].iloc[-1] - investment

        
            
            # Buy and Hold for comparison
            history['Buy_Hold_Value'] = investment * (1 + history['Daily_Ret']).cumprod()

            # --- 3. DASHBOARD DISPLAY ---
            st.title(f" Quant Model: {ticker}")
            
            # Regression Metrics
            current_price = history['Close'].iloc[-1]
            fair_value = history['Regression_Line'].iloc[-1]
            deviation = ((current_price - fair_value) / fair_value) * 100
            
            c1, c2, c3 = st.columns(3)
            c1.metric("Current Price", f"${current_price:.2f}")
            c2.metric("Model Fair Value", f"${fair_value:.2f}")
            c3.metric("Valuation Gap", f"{deviation:.1f}%", 
                      delta="Overvalued" if deviation > 0 else "Undervalued", 
                      delta_color="inverse")
            
            # --- DASHBOARD DISPLAY ---
            st.title(f" Portfolio P&L: {ticker}")
            
            # Row 1: The "Bot" Performance
            st.subheader("Bot Strategy Results")
            c1, c2, c3 = st.columns(3)
            c1.metric("Final Value", f"${history['Portfolio_Value'].iloc[-1]:,.2f}")
            c2.metric("Total P&L", f"${strategy_final_pnl:,.2f}", delta=f"{(strategy_final_pnl/investment):.1%}")
            c3.metric("Status", "STAYING IN CASH" if history['Signal'].iloc[-1] == 0 else "FULLY INVESTED")

            # Row 2: The "Market" Performance (Buy & Hold)
            st.subheader("Buy & Hold Comparison")
            m1, m2, m3 = st.columns(3)
            m1.metric("Market Final Value", f"${history['Buy_Hold_Value'].iloc[-1]:,.2f}")
            m2.metric("Market P&L", f"${market_final_pnl:,.2f}", delta=f"{(market_final_pnl/investment):.1%}", delta_color="normal")
            # This shows your 'Edge'
            edge = strategy_final_pnl - market_final_pnl
            m3.metric("Your Edge (Alpha)", f"${edge:,.2f}", delta=f"Beat Market" if edge > 0 else "Below Market")
            history = history.round(2)
# --- VISUALS ---
            st.divider()
            st.subheader("Strategy Performance vs. Market ($)")
            comparison_chart = pd.DataFrame({
                "Quant Strategy": history['Portfolio_Value'],
                "Buy & Hold": history['Buy_Hold_Value']
            })
            st.line_chart(comparison_chart)

            # --- TECHNICAL CHARTS ---
            col_left, col_right = st.columns(2)
            
            with col_left:
                st.subheader("Price vs. Fair Value (Regression)")
                st.line_chart(history[['Close', 'Regression_Line']])
            
            with col_right:
                st.subheader("MACD Momentum (Crossover)")
                # This chart shows you exactly when momentum turned bullish
                st.line_chart(history[['MACD', 'Signal_Line']])

            # --- 8. THE BOT VERDICT (Actionable Intelligence) ---
            st.divider()
            st.header("🤖 Bot Verdict & Recommendations")
            
            # Detailed Logic for Verdict
            is_above_sma = current_price > history['SMA'].iloc[-1]
            is_undervalued = deviation < 0
            is_bullish_momentum = history['MACD'].iloc[-1] > history['Signal_Line'].iloc[-1]
            
            v_col1, v_col2 = st.columns([1, 2])
            
            with v_col1:
                # Triple Filter Check
                if is_above_sma and is_undervalued and is_bullish_momentum:
                    st.success("🚀 STRONG BUY: Trend, Value, and Momentum align.")
                elif is_above_sma and is_bullish_momentum:
                    st.info("📈 MOMENTUM BUY: Trending up with strength, but not 'cheap'.")
                elif is_undervalued and not is_above_sma:
                    st.warning("⚖️ VALUE TRAP: Price is cheap, but trend is still down.")
                else:
                    st.error("⚠️ AVOID: Strategy conditions not met.")

            with v_col2:
                # Explain the MACD state to the user
                st.write(f"**Trend:** {'Above' if is_above_sma else 'Below'} SMA")
                st.write(f"**Value:** {abs(deviation):.1f}% {'Over' if deviation > 0 else 'Under'} Fair Value")
                st.write(f"**Momentum:** {'Bullish' if is_bullish_momentum else 'Bearish'} Crossover")

            # --- 9. PRICE TARGETS ---
            st.subheader("🔮 Price Target Projection")
            target_days = [30, 90, 180]
            projections = [fair_value + (slope * days) for days in target_days]
            
            p_col1, p_col2, p_col3 = st.columns(3)
            p_col1.metric("30-Day Target", f"${projections[0]:.2f}")
            p_col2.metric("90-Day Target", f"${projections[1]:.2f}")
            p_col3.metric("180-Day Target", f"${projections[2]:.2f}")

    except Exception as e:
        st.error(f"Error: {e}")
  
else:
    # This shows if the ticker box is deleted
    st.info("💡 Enter a ticker symbol (like AAPL or BTC-USD) to see the P&L analysis.")