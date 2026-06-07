# -*- coding: utf-8 -*-
"""
Multithreading approach IB - Stream price and store the LTP of each ticker

@author: Mayank Rasu (http://rasuquant.com)
"""


from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract
import threading
import time

# tickers = ["AMZN", "FB", "INTC"]
tickers = ["BTC", "ETH", "LTC", "MATIC", "BCH"]
# tickers = ["LINK"]
# tickers = ["USD.JPY"]
# tickers = ["LUNR"]

class TradeApp(EWrapper, EClient):
    def __init__(self):
        EClient.__init__(self, self)
        self.lastPrice = {} 
        
    def tickPrice(self, reqId, tickType, price, attrib):
        super().tickPrice(reqId, tickType, price, attrib)
        #print("TickPrice. TickerId:", reqId, "tickType:", tickType, "Price:", price)
        self.lastPrice[reqId] = price # Every new tick updates a value (price) of a key (stock) in the dictionary
        print(app.lastPrice)

def stock(symbol,sec_type="STK",currency="USD",exchange="SMART"):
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

def streamSnapshotData(tickers):
    """stream tick leve data"""
    for ticker in tickers:
        app.reqMktData(reqId=tickers.index(ticker), 
                        contract=crypto(ticker),
                        genericTickList="",
                        snapshot=False,
                        regulatorySnapshot=False,
                        mktDataOptions=[])
        time.sleep(1) #Ensures that streaming starts for each ticker

# def streamSnapshotData(req_num,contract):
#     app.reqMktData(reqId=req_num, 
#                    contract=contract,
#                    genericTickList="",
#                    snapshot=False,
#                    regulatorySnapshot=False,
#                    mktDataOptions=[])
    
def last_price(ticker):
    return app.lastPrice[tickers.index(ticker)]
    
def connection():
    app.run()

app = TradeApp()
app.connect(host='127.0.0.1', port=7497, clientId=23) #port 4002 for ib gateway paper trading/7497 for TWS paper trading

ConThread = threading.Thread(target=connection)
ConThread.start()
time.sleep(2)

streamThread = threading.Thread(target=streamSnapshotData, args=(tickers,))
streamThread.start()
time.sleep(5) #some lag added to ensure that streaming has started

# for ticker in tickers:
#     streamSnapshotData(tickers.index(ticker),crypto(ticker))
#     time.sleep(2)

# app.lastPrice
# last_price("LINK")
for ticker in tickers:
    print(f"{ticker}: {last_price(ticker)}")
    