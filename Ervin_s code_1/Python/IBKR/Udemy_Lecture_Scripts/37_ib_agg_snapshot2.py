# -*- coding: utf-8 -*-
"""
IB API - streaming aggregated snapshot data

@author: Mayank Rasu (http://rasuquant.com/wp/)
"""

# Import libraries
from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract
import threading
import time


class TradeApp(EWrapper, EClient): 
    def __init__(self): 
        EClient.__init__(self, self) 

    # def tickString(self, reqId, tickType, value):
    #     super().tickString(reqId, tickType, value)
    #     values = value.split(";")
    #     if tickType==48:
    #         print("TickString. TickerId:", reqId, "Type:", tickType,
    #               "Last Price:", values[0], "Last Size:", values[1],
    #               "Time:", values[2], "VWAP:", values[-2])
    
    def tickString(self, reqId, tickType, value):
        super().tickString(reqId, tickType, value)
        print("TickString. TickerId:", reqId, "Type:", tickType, "Value:", value)
        
        
def usTechStk(symbol,sec_type="STK",currency="USD",exchange="ISLAND"):
    contract = Contract()
    contract.symbol = symbol
    contract.secType = sec_type
    contract.currency = currency
    contract.exchange = exchange
    return contract 

def crypto(symbol, sec_type="CRYPTO", currency="USD", exchange="PAXOS"):
    contract = Contract() #See contract.py for info. Right click on TWS and go to Financial info
    contract.symbol = symbol 
    contract.secType = sec_type 
    contract.currency = currency 
    contract.exchange = exchange 
    return contract

def forex(symbol, sec_type="CASH", exchange="IDEALPRO"):
    contract = Contract() #See contract.py for info. Right click on TWS and go to Financial info
    contract.symbol = symbol.split('.')[0] 
    contract.secType = sec_type 
    contract.currency = symbol.split('.')[1] 
    contract.exchange = exchange 
    return contract


def streamSnapshotData(req_num,contract):
    """stream tick leve data"""
    app.reqMktData(reqId=req_num, 
                   contract=contract,
                   genericTickList="233",
                   snapshot=False,
                   regulatorySnapshot=False,
                   mktDataOptions=[])
    
def websocket_con():
    app.run()

app = TradeApp()
app.connect(host='127.0.0.1', port=4002, clientId=5) #port 4002 for ib gateway paper trading/7497 for TWS paper trading
con_thread = threading.Thread(target=websocket_con, daemon=True)
con_thread.start()
time.sleep(2)

tickers = ["BTC", "ETH", "LTC", "MATIC", "BCH", "LINK", "UNI", "AAVE"] 
# tickers = ["USD.JPY", "AUD.USD"]
for ticker in tickers:
    streamSnapshotData(tickers.index(ticker),crypto(ticker))
