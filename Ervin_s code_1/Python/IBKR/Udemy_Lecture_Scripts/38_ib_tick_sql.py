"""
IB API - storing tick data in sql db

"""
# Import libraries
from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract
import datetime as dt
import threading
import time
import sqlite3
from decimal import Decimal


class TradeApp(EWrapper, EClient): 
    def __init__(self): 
        EClient.__init__(self, self) 

    def tickByTickAllLast(self, reqId, tickType, time, price, size, tickAtrribLast, exchange, specialConditions):
        super().tickByTickAllLast(reqId, tickType, time, price, size, tickAtrribLast, exchange, specialConditions)
        if tickType == 1:
            pass
        else:
            c=db.cursor()
            for ms in range(100): #Adding arbitrary miliseconds using dt.timedelta(millisenconds) to differentiate ticks that happen at the exact same time since SQL table primary key is 'time' 
                try:
                    print(" ReqId:", reqId, "Time:", (dt.datetime.fromtimestamp(time)+dt.timedelta(milliseconds=ms)).strftime("%Y%m%d %H:%M:%S.%f"), "Price:", price, "Size:", size)
                    vals = [(dt.datetime.fromtimestamp(time)+dt.timedelta(milliseconds=ms)).strftime("%Y%m%d %H:%M:%S.%f"),price, float(size)]
                    print(type(vals[2]))
                    # vals = [(dt.datetime.fromtimestamp(time)+dt.timedelta(milliseconds=ms)).strftime("%Y%m%d %H:%M:%S.%f"),price]
                    query = "INSERT INTO TICKER{}(time,price,size) VALUES (?,?,?)".format(reqId)
                    # query = "INSERT INTO TICKER{}(time,price) VALUES (?,?)".format(reqId)
                    c.execute(query,vals)
                    break
                except Exception as e:
                    print("ERROR")
                    print(e)
        try:
            db.commit()
        except:
            db.rollback() #If there's an error, roll it back
        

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

def streamData(req_num,contract):
    """stream tick leve data"""
    app.reqTickByTickData(reqId=req_num, 
                          contract=contract,
                          tickType="AllLast",
                          numberOfTicks=0,
                          ignoreSize=True)
    
def websocket_con(tickers):
    global db #Make db a global variable
    db = sqlite3.connect("C:/Users/ervin/Desktop/Python/IBKR_Udemy/streaming_data/ticks.db") #db created here because SQLite objects can only be used in the same thread
    c=db.cursor()
    for i in range(len(tickers)):
        c.execute("CREATE TABLE IF NOT EXISTS TICKER{} (time datetime primary key,price real(15,5), size real(30,15))".format(i)) #Create SQL table
    try:
        db.commit()
    except:
        db.rollback()
    app.run()

tickers = ["BTC", "ETH"]
app = TradeApp()
app.connect(host='127.0.0.1', port=7497, clientId=23) #port 4002 for ib gateway paper trading/7497 for TWS paper trading
con_thread = threading.Thread(target=websocket_con, args=(tickers,), daemon=True) #If target function has any arguments, arg=(tickers,) has to be included 
con_thread.start()
time.sleep(2)

for ticker in tickers:
    streamData(tickers.index(ticker),crypto(ticker))
 