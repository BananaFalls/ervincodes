# -*- coding: utf-8 -*-
"""
IB API - streaming aggregated snapshot data

https://interactivebrokers.github.io/tws-api/md_receive.html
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

    def tickPrice(self, reqId, tickType, price, attrib):
        super().tickPrice(reqId, tickType, price, attrib)
        ## Print generic
        # print("TickPrice. TickerId:", reqId, "tickType:", tickType, "Price:", price)
        
        # Print last price
        if tickType == 4:
            print("TickerId:", reqId, "TickType:", tickType, "Last price:", price)
        # # Print last close
        # if tickType == 9:
        #     print("TickerId:", reqId, "TickType:", tickType, "Last close:", price)
        # # Print high of day
        # if tickType == 6:
        #     print("TickerId:", reqId, "TickType:", tickType, "Day High:", price)
        # # Print low of day
        # if tickType == 7:
        #     print("TickerId:", reqId, "TickType:", tickType, "Day Low:", price)

    def tickSize(self, reqId, tickType, size):
        super().tickSize(reqId, tickType, size)
        ## Print generic 
        # print("TickSize. TickerId:", reqId, "TickType:", tickType, "Size:", size)
        
        # # Print volume
        # if tickType == 8:
        #     print("TickSize. TickerId:", reqId, "TickType:", tickType, "Volume:", size)
        # Print Last size
        if tickType == 5:
            print("TickerId:", reqId, "TickType:", tickType, "Last size:", size)
    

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

#https://interactivebrokers.github.io/tws-api/tick_types.html
def streamSnapshotData(req_num,contract):
    """stream tick level data"""
    app.reqMktData(reqId=req_num, 
                   contract=contract,
                   genericTickList="233",
                   snapshot=False,
                   regulatorySnapshot=False,
                   mktDataOptions=[])
    
def websocket_con():
    app.run()

app = TradeApp()
app.connect(host='127.0.0.1', port=4002, clientId=12) #port 4002 for ib gateway paper trading/7497 for TWS paper trading
con_thread = threading.Thread(target=websocket_con, daemon=True)
con_thread.start()
time.sleep(2)

tickers = ["BTC", "ETH", "LTC", "MATIC", "BCH", "LINK", "UNI", "AAVE"] 
# tickers = ["USD.JPY"]
for ticker in tickers:
    streamSnapshotData(tickers.index(ticker),crypto(ticker))