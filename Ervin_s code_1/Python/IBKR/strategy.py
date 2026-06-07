# -*- coding: utf-8 -*-
"""
Created on Sun May  7 11:01:27 2023

1. Get setups day before
2. Monitor list of stocks next day
3. Get volume etc
4. Execute 
5. Run on cloud

Potential strategies:
1. 5% from 52-week high, above all 3 SMAs, tight range for past 3 days. Live Rvol 1.5x normal


Notes:
- How to include SQL 
- Can implement medium term ideas with stipulated stop loss

"""
#%% Scanner

from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract
import pandas as pd
import threading
import time

class TradeApp(EWrapper, EClient): 
    def __init__(self): 
        EClient.__init__(self, self) 
        self.data = {}
        
    def historicalData(self, reqId, bar):
        if reqId not in self.data:
            self.data[reqId] = [{"Date":bar.date,"Open":bar.open,"High":bar.high,"Low":bar.low,"Close":bar.close,"Volume":bar.volume}]
        else:
            self.data[reqId].append({"Date":bar.date,"Open":bar.open,"High":bar.high,"Low":bar.low,"Close":bar.close,"Volume":bar.volume})
        print("reqID:{}, date:{}, open:{}, high:{}, low:{}, close:{}, volume:{}".format(reqId,bar.date,bar.open,bar.high,bar.low,bar.close,bar.volume))
        
    def historicalDataEnd(self, reqId, start, end): #Triggered automatically once historicalData function is completed
        super().historicalDataEnd(reqId, start, end)
        print("HistoricalDataEnd. ReqId:", reqId, "from", start, "to", end)
        event.set()

def usTechStk(symbol,sec_type="STK",currency="USD",exchange="ISLAND"):
    contract = Contract()
    contract.symbol = symbol
    contract.secType = sec_type
    contract.currency = currency
    contract.exchange = exchange
    return contract 

def forex(pair,sec_type="CASH",exchange="IDEALPRO"):
    contract = Contract()
    contract.symbol = pair.split("/")[0]
    contract.secType = sec_type
    contract.currency = pair.split("/")[1]
    contract.exchange = exchange
    return contract 

def crypto(symbol, sec_type="CRYPTO", currency="USD", exchange="PAXOS"):
    contract = Contract() #See contract.py for info. Right click on TWS and go to Financial info
    contract.symbol = symbol 
    contract.secType = sec_type 
    contract.currency = currency 
    contract.exchange = exchange 
    return contract

def histData(req_num,contract,duration,candle_size, dataType='ADJUSTED_LAST'):
    """extracts historical data"""
    app.reqHistoricalData(reqId=req_num, 
                          contract=contract,
                          endDateTime='',
                          durationStr=duration,
                          barSizeSetting=candle_size,
                          whatToShow=dataType,
                          useRTH=1,
                          formatDate=1,
                          keepUpToDate=0,
                          chartOptions=[])	 # EClient function to request contract details

def websocket_con():
    app.run()
    
app = TradeApp()
app.connect(host='127.0.0.1', port=7497, clientId=23) #port 4002 for ib gateway paper trading/7497 for TWS paper trading
con_thread = threading.Thread(target=websocket_con, daemon=True)
con_thread.start()
time.sleep(1) # some latency added to ensure that the connection is established

event = threading.Event()

# tickers = ["BTC", "ETH", "LTC", "MATIC", "BCH"]
# tickers = ["EUR/USD","GBP/USD", "USD/JPY","AUD/USD","USD/CNH","USD/CAD","AUD/NZD","CHF/USD", "USD/MXN"]
tickers = ["BTC", "ETH", "LTC", "MATIC", "BCH", "EUR/USD","GBP/USD", "USD/JPY","AUD/USD","USD/CNH","USD/CAD","AUD/NZD","CHF/USD", "USD/MXN"]
shortlist = []

for ticker in tickers:
    event.clear() #Clear the event flag
    if '/' in ticker:
        histData(tickers.index(ticker),forex(ticker),'1 Y', '1 day', 'MIDPOINT')
    else:
        histData(tickers.index(ticker),crypto(ticker),'1 Y', '1 day')
    event.wait() #Wait for the event flag to be set, which is done in the historicalDataEnd EWrapper function
    
###################storing trade app object in dataframe#######################
def dataDataframe(symbols,TradeApp_obj):
    "returns extracted historical data in dataframe format"
    df_data = {}
    for symbol in symbols:
        df_data[symbol] = pd.DataFrame(TradeApp_obj.data[symbols.index(symbol)])
        df_data[symbol].set_index("Date",inplace=True)
    return df_data

# def dataDataframe(TradeApp_obj,symbols, symbol): #Added 'symbols' argument so that in the main function, we can work with a standalone dataframe instead of a dictionary of dataframes
#     "returns extracted historical data in dataframe format"
#     df = pd.DataFrame(TradeApp_obj.data[symbols.index(symbol)])
#     df.set_index("Date",inplace=True)
#     return df

#extract and store historical data in dataframe
historicalData = dataDataframe(tickers,app)

# for ticker in historicalData:
#     historicalData[ticker]["52W High"] = max(historicalData[ticker]["High"])
#     historicalData[ticker]["SMA50"] = historicalData[ticker]["Close"].rolling(50).mean()
#     historicalData[ticker]["SMA200"] = historicalData[ticker]["Close"].rolling(200).mean()
#     if historicalData[ticker]["SMA50"][-1] > historicalData[ticker]["SMA200"][-1] and \
#         historicalData[ticker]["Close"][-1] > historicalData[ticker]["SMA200"][-1] and \
#         historicalData[ticker]["Close"][-1]*1.05 >= historicalData[ticker]["52W High"][-1]:
#             shortlist.append(ticker)
            

    # df.dropna(inplace=True)

#%% Trading strategy

# Import libraries
from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract
from ibapi.order import Order
import pandas as pd
import threading
import time

class TradeApp(EWrapper, EClient): 
    def __init__(self): 
        EClient.__init__(self, self) 
        self.data = {}
        self.pos_df = pd.DataFrame(columns=['Account', 'Symbol', 'SecType',
                                    'Currency', 'Position', 'Avg cost'])
        self.order_df = pd.DataFrame(columns=['PermId', 'ClientId', 'OrderId',
                                          'Account', 'Symbol', 'SecType',
                                          'Exchange', 'Action', 'OrderType',
                                          'TotalQty', 'CashQty', 'LmtPrice',
                                          'AuxPrice', 'Status'])
        
    def historicalData(self, reqId, bar):
        # print(f'Time: {bar.date}, Open: {bar.open}, Close: {bar.close}')
        if reqId not in self.data:
            self.data[reqId] = [{"Date":bar.date,"Open":bar.open,"High":bar.high,"Low":bar.low,"Close":bar.close,"Volume":bar.volume}]
        else:
            self.data[reqId].append({"Date":bar.date,"Open":bar.open,"High":bar.high,"Low":bar.low,"Close":bar.close,"Volume":bar.volume})

    def nextValidId(self, orderId):
        super().nextValidId(orderId)
        self.nextValidOrderId = orderId
        print("NextValidId:", orderId)
        
    def position(self, account, contract, position, avgCost):
        super().position(account, contract, position, avgCost)
        dictionary = {"Account":account, "Symbol": contract.symbol, "SecType": contract.secType,
                      "Currency": contract.currency, "Position": position, "Avg cost": avgCost}
        self.pos_df = self.pos_df.append(dictionary, ignore_index=True)
        
    def positionEnd(self): #Another callback from the documentation to avoid having duplicate position reporting
        print("Latest position data extracted")
        
    def openOrder(self, orderId, contract, order, orderState):
        super().openOrder(orderId, contract, order, orderState)
        dictionary = {"PermId":order.permId, "ClientId": order.clientId, "OrderId": orderId, 
                      "Account": order.account, "Symbol": contract.symbol, "SecType": contract.secType,
                      "Exchange": contract.exchange, "Action": order.action, "OrderType": order.orderType,
                      "TotalQty": order.totalQuantity, "CashQty": order.cashQty, 
                      "LmtPrice": order.lmtPrice, "AuxPrice": order.auxPrice, "Status": orderState.status}
        self.order_df = self.order_df.append(dictionary, ignore_index=True)
        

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

def histData(req_num,contract,duration,candle_size): #Uses reqHistoricalData to get data from IB servers and stores in app.data
    """extracts historical data"""
    app.reqHistoricalData(reqId=req_num, 
                          contract=contract,
                          endDateTime='',
                          durationStr=duration,
                          barSizeSetting=candle_size,
                          whatToShow='ADJUSTED_LAST',
                          useRTH=1,
                          formatDate=1,
                          keepUpToDate=0,
                          chartOptions=[])	 # EClient function to request contract details


def websocket_con():
    app.run()

app = TradeApp()
app.connect(host='127.0.0.1', port=7497, clientId=23) #port 4002 for ib gateway paper trading/7497 for TWS paper trading
con_thread = threading.Thread(target=websocket_con, daemon=True)
con_thread.start()


tickers = ["BTC", "ETH", "LTC", "MATIC", "BCH"]
capital = 10000000

def dataDataframe(TradeApp_obj,symbols, symbol): #Added 'symbols' argument so that in the main function, we can work with a standalone dataframe instead of a dictionary of dataframes
    "returns extracted historical data in dataframe format"
    df = pd.DataFrame(TradeApp_obj.data[symbols.index(symbol)])
    df.set_index("Date",inplace=True)
    return df

################### SIGNALS #########################

def MACD(DF,a=12,b=26,c=9):
    """function to calculate MACD
       typical values a(fast moving average) = 12; 
                      b(slow moving average) =26; 
                      c(signal line ma window) =9"""
    df = DF.copy()
    df["MA_Fast"]=df["Close"].ewm(span=a,min_periods=a).mean()
    df["MA_Slow"]=df["Close"].ewm(span=b,min_periods=b).mean()
    df["MACD"]=df["MA_Fast"]-df["MA_Slow"]
    df["Signal"]=df["MACD"].ewm(span=c,min_periods=c).mean()
    # df.dropna(inplace=True) #dropna removed because NAs will be dropped in main function below
    return df

def stochOscltr(DF,a=20,b=3):
    """function to calculate Stochastics
       a = lookback period
       b = moving average window for %D"""
    df = DF.copy()
    df['C-L'] = df['Close'] - df['Low'].rolling(a).min()
    df['H-L'] = df['High'].rolling(a).max() - df['Low'].rolling(a).min()
    df['%K'] = df['C-L']/df['H-L']*100
    #df['%D'] = df['%K'].ewm(span=b,min_periods=b).mean()
    return df['%K'].rolling(b).mean()

def atr(DF,n):
    "function to calculate True Range and Average True Range"
    df = DF.copy()
    df['H-L']=abs(df['High']-df['Low'])
    df['H-PC']=abs(df['High']-df['Close'].shift(1))
    df['L-PC']=abs(df['Low']-df['Close'].shift(1))
    df['TR']=df[['H-L','H-PC','L-PC']].max(axis=1,skipna=False)
    #df['ATR'] = df['TR'].rolling(n).mean()
    df['ATR'] = df['TR'].ewm(com=n,min_periods=n).mean()
    return df['ATR']

################### ORDER TYPES #########################

def marketOrder(direction,quantity):
    order = Order()
    order.action = direction
    order.orderType = "MKT"
    order.totalQuantity = quantity
    return order

def stopOrder(direction,quantity,st_price):
    order = Order()
    order.action = direction
    order.orderType = "STP"
    order.totalQuantity = quantity
    order.auxPrice = st_price
    return order

################### MAIN #########################

def main():
    app.data = {}
    
    #Initiate blank dataframe for positions
    app.pos_df = pd.DataFrame(columns=['Account', 'Symbol', 'SecType',
                            'Currency', 'Position', 'Avg cost'])
    
    #Initiate blank dataframe for orders
    app.order_df = pd.DataFrame(columns=['PermId', 'ClientId', 'OrderId',
                                      'Account', 'Symbol', 'SecType',
                                      'Exchange', 'Action', 'OrderType',
                                      'TotalQty', 'CashQty', 'LmtPrice',
                                      'AuxPrice', 'Status'])
    
    #Request current positions
    app.reqPositions()
    time.sleep(2)
    pos_df = app.pos_df
    pos_df.drop_duplicates(inplace=True,ignore_index=True) # position callback tends to give duplicate values
    print(pos_df)

    #Request current orders
    app.reqOpenOrders()
    time.sleep(2)
    ord_df = app.order_df
    print(ord_df)
    
    for ticker in tickers:
        print("starting passthrough for.....",ticker)
        
        #Get historical data and calculate indicators
        histData(tickers.index(ticker),crypto(ticker),'5 D', '5 mins') #Count how many rows to estimate time taken to extract
        time.sleep(5) #Can change sleep time if 5 seconds is too long
        df = dataDataframe(app,tickers,ticker)
        df["stoch"] = stochOscltr(df)
        df["macd"] = MACD(df)["MACD"]
        df["signal"] = MACD(df)["Signal"]
        df["atr"] = atr(df,60)
        df.dropna(inplace=True)
        print(df.tail(5))
        #Determine capital to invest
        quantity = int(capital/df["Close"][-1]) #Using the full capital defined above. Int changes it into a round number
        if quantity == 0: #If stock costs too much, ignore and continue
            continue
        

        #TEST TEST
        # if len(pos_df)==0:
        #     if df["Close"][-1]>100:
        #             print("YES")
        #             app.reqIds(-1) #Get new order ID
        #             time.sleep(2)
        #             order_id = app.nextValidOrderId #Store new order ID
        #             #Place 2 orders, one BUY and one STOP
        #             app.placeOrder(order_id,usTechStk("INTC"),marketOrder("BUY",quantity))
        #             app.placeOrder(order_id+1,usTechStk("INTC"),stopOrder("SELL",quantity,round(df["Close"][-1]-df["atr"][-1],1))) #Order+1 increments the order automatically without requesting new ID since both orders come together

        #Strategy implementation
        if len(pos_df)==0:
            if df["macd"][-1]> df["signal"][-1] and \
               df["stoch"][-1]> 30 and \
               df["stoch"][-1] > df["stoch"][-2]:
                   app.reqIds(-1) #Get new order ID
                   time.sleep(2)
                   order_id = app.nextValidOrderId #Store new order ID
                   #Place 2 orders, one BUY and one STOP
                   app.placeOrder(order_id,crypto(ticker),marketOrder("BUY",quantity))
                   app.placeOrder(order_id+1,crypto(ticker),stopOrder("SELL",quantity,round(df["Close"][-1]-df["atr"][-1],1))) #Order+1 increments the order automatically without requesting new ID since both orders come together
                   # round() is required by exchanges because they don't accept decimal places orders
                   
        elif len(pos_df)!=0 and ticker not in pos_df["Symbol"].tolist():
            if df["macd"][-1]> df["signal"][-1] and \
               df["stoch"][-1]> 30 and \
               df["stoch"][-1] > df["stoch"][-2]:
                   app.reqIds(-1) 
                   time.sleep(2)
                   order_id = app.nextValidOrderId 
                   app.placeOrder(order_id,crypto(ticker),marketOrder("BUY",quantity))
                   app.placeOrder(order_id+1,crypto(ticker),stopOrder("SELL",quantity,round(df["Close"][-1]-df["atr"][-1],1))) 
        
        elif len(pos_df)!=0 and ticker in pos_df["Symbol"].tolist():
            if pos_df[pos_df["Symbol"]==ticker]["Position"].sort_values(ascending=True).values[-1] == 0:
                if df["macd"][-1]> df["signal"][-1] and \
                   df["stoch"][-1]> 30 and \
                   df["stoch"][-1] > df["stoch"][-2]:
                   app.reqIds(-1)
                   time.sleep(2)
                   order_id = app.nextValidOrderId
                   app.placeOrder(order_id,crypto(ticker),marketOrder("BUY",quantity))
                   app.placeOrder(order_id+1,crypto(ticker),stopOrder("SELL",quantity,round(df["Close"][-1]-df["atr"][-1],1)))
            
            elif pos_df[pos_df["Symbol"]==ticker]["Position"].sort_values(ascending=True).values[-1] > 0:
                ord_id = ord_df[ord_df["Symbol"]==ticker]["OrderId"].sort_values(ascending=True).values[-1]
                old_quantity = pos_df[pos_df["Symbol"]==ticker]["Position"].sort_values(ascending=True).values[-1]
                app.cancelOrder(ord_id)
                app.reqIds(-1)
                time.sleep(2)
                order_id = app.nextValidOrderId
                app.placeOrder(order_id,crypto(ticker),stopOrder("SELL",old_quantity,round(df["Close"][-1]-df["atr"][-1],1)))


#extract and store historical data in dataframe repetitively
starttime = time.time()
timeout = time.time() + 60*10 #60*60*6
while time.time() <= timeout:
    main()
    print("Waiting for next iteration..")
    time.sleep(300 - ((time.time() - starttime) % 300.0))
