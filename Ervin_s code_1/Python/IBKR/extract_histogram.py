# -*- coding: utf-8 -*-
"""
Created on Tue Aug 22 15:53:25 2023

Extract Histogram for multiple stocks and find highest volume level

See https://interactivebrokers.github.io/tws-api/historical_bars.html for documentation
"""

from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract
import pandas as pd
import threading
import time
import re

class TradeApp(EWrapper, EClient): 
    def __init__(self): 
        EClient.__init__(self, self) 
        self.data = {}
        self.contract_id = {} # Need contract ID to get position level PnL. Sample: {"AAPL": 1234, "INTC": 4567}
        self.histogram_data = {}
    
    def histogramData(self, reqId, items): 
        # print("HistogramData. ReqId:", reqId, "HistogramDataList:", "[%s]" % "; ".join(map(str, items)))
        self.histogram_data[reqId] = str(items)
  
def crypto(symbol, sec_type="CRYPTO", currency="USD", exchange="PAXOS"):
    contract = Contract() #See contract.py for info. Right click on TWS and go to Financial info
    contract.symbol = symbol 
    contract.secType = sec_type 
    contract.currency = currency 
    contract.exchange = exchange 
    return contract

def histData(req_num, contract, period):
    """extracts histogram data"""
    app.reqHistogramData(tickerId=req_num, 
                         contract=contract, 
                         useRTH=1, 
                         timePeriod=period)

def websocket_con():
    app.run()
    
app = TradeApp()
app.connect(host='127.0.0.1', port=7497, clientId=20) #port 4002 for ib gateway paper trading/7497 for TWS paper trading
con_thread = threading.Thread(target=websocket_con, daemon=True)
con_thread.start()
time.sleep(1) # some latency added to ensure that the connection is established

tickers = ["BTC", "ETH", "LTC", "MATIC", "BCH"]
    
for ticker in tickers:
    histData(tickers.index(ticker),crypto(ticker), '1 day')
    
# time.sleep(10)

def dataDataframe(tickers, TradeApp_obj):
    "Returns extracted historical data in a dictionary of dataframes"

    # Initialize an empty dictionary to store DataFrames
    dataframe_dict = {}
    
    # Iterate through the dictionary
    for key, value in TradeApp_obj.histogram_data.items():
        # Extracting Price and Size information using regex
        matches = re.findall(r'Price: ([\d.]+), Size: (\d+)', value)
        
        # Creating a list of dictionaries to store Price and Size data
        data_list = [{'Price': float(match[0]), 'Size': int(match[1])} for match in matches]
        
        # Creating a DataFrame from the list of dictionaries
        df = pd.DataFrame(data_list)
        
        # Storing the DataFrame in the dictionary using the original key
        dataframe_dict[key] = df
    return dataframe_dict

# Give program time to extract the data from IBKR
while len(app.histogram_data) != len(tickers):
    time.sleep(1) 

# Get dictionary of dataframes for each ticker
if len(app.histogram_data) == len(tickers):
    hist_dfs = dataDataframe(tickers, app)

    # Find the row with the largest size for each key
    max_volume_df = {key: df.loc[df['Size'].idxmax()] for key, df in hist_dfs.items()}

for ticker in tickers:
    reqID = tickers.index(ticker)
    maxVol = max_volume_df[reqID].Size
    maxPrice = max_volume_df[reqID].Price
    print(f"{ticker} did the most volume of {maxVol} at {maxPrice}")

app.discconnect()
