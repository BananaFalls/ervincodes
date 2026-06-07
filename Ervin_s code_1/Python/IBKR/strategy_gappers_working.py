# -*- coding: utf-8 -*-
"""
Gappers Follow Through strategy implementation

Strategy logistics:
- Scan for gappers 
- Wait for 15 mins and run additional filters:
    1. AVAT > 2x
    2. Price > 3M High of previous day
    3. Buy when break above 15 min trading range high
- close out only if price his either TP/SL

"""

from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract
from ibapi.order import Order
from ibapi.execution import *
import pandas as pd
import time
import threading

#TODO: Get tickers using other methods

ib_acct = "DU5512278" #update the ib account (different from real account and paper account)
tickers = ["BTC", "ETH", "LTC", "MATIC", "BCH", "LINK", "UNI", "AAVE"]
pos_size = 3000 # Position for each ticker will not be more than $3000
profit_limit = 1000
loss_limit = -500


class TradeApp(EWrapper, EClient):
    def __init__(self):
        EClient.__init__(self, self)
        self.pos_df = pd.DataFrame(columns=['Account', 'Symbol', 'SecType', 'Currency', 'Position', 'Avg cost'])
        self.order_df = pd.DataFrame(columns=['PermId', 'ClientId', 'OrderId',
                                  'Account', 'Symbol', 'SecType',
                                  'Exchange', 'Action', 'OrderType',
                                  'TotalQty', 'CashQty', 'LmtPrice',
                                  'AuxPrice', 'Status'])
        self.execution_df = pd.DataFrame(columns=['ReqId', 'PermId', 'Symbol',
                                          'SecType', 'Currency', 'ExecId',
                                          'Time', 'Account', 'Exchange',
                                          'Side', 'Shares', 'Price',
                                          'AvPrice', 'cumQty', 'OrderRef'])    
        self.hist_data = {} # Sample: {0:[{"date": __, "open": __, }, {}, {}, {}], 1:[{}, {}, {}]}   
        self.last_price = {} # Used with tickPrice function to stream live prices
        self.hi_price = {}
        self.lo_price = {}
        self.pos_pnl = {} # Saves position level PnL. Sample: {0:737, 1:900} --> In dollars
        self.contract_id = {} # Need contract ID to get position level PnL. Sample: {"AAPL": 1234, "INTC": 4567}
        self.av_volume = {} # To save average volume extracted from fetchHistorical function below

##### wrapper function for reqMktData. this function handles streaming market data  (last current price)
    def tickPrice(self, reqId, tickType, price, attrib):    
        super().tickPrice(reqId, tickType, price, attrib)
        #print("TickPrice. TickerId:", reqId, "tickType:", tickType, "Price:", price)
        if tickType == 4:
            self.last_price[reqId] = price

# ##### wrapper function for reqScannerSubscription. this function handles scanner output           
#     def scannerData(self, reqId, rank, contractDetails, distance, benchmark, projection, legsStr):
#         super().scannerData(reqId, rank, contractDetails, distance, benchmark, projection, legsStr)
#         print("ScannerData. ReqId:", reqId, ScanData(contractDetails.contract, rank, distance, benchmark, projection, legsStr))
#         tickers.append(contractDetails.contract.symbol) # Store symbols in tickers global variable list
                   
####  wrapper function for reqIds. this function manages the Order ID.
    def nextValidId(self, orderId):
        super().nextValidId(orderId)
        self.nextValidOrderId = orderId
        print("NextValidId:", orderId)

#####   wrapper function for reqContractDetails. this function gives the contract ID for a given contract to be used in requesting PnL.
    def contractDetails(self, reqId, contractDetails):
        string = str(contractDetails.contract).split(",")
        if string[1] not in self.contract_id:
            self.contract_id[string[1]] = string[0]

#####   wrapper function for reqHistoricalData. this function gives the candle historical data
    def historicalData(self, reqId, bar):
        if reqId not in self.hist_data:
            self.hist_data[reqId] = [{"Date":bar.date,"Open":bar.open,"High":bar.high,"Low":bar.low,"Close":bar.close,"Volume":bar.volume}]
        else:
            self.hist_data[reqId].append({"Date":bar.date,"Open":bar.open,"High":bar.high,"Low":bar.low,"Close":bar.close,"Volume":bar.volume})
        print("reqID:{}, date:{}, open:{}, high:{}, low:{}, close:{}, volume:{}".format(reqId,bar.date,bar.open,bar.high,bar.low,bar.close,bar.volume))

#####   wrapper function for reqHistoricalData. this function triggers when historical data extraction is completed      
    def historicalDataEnd(self, reqId, start, end):
        super().historicalDataEnd(reqId, start, end)
        print("HistoricalDataEnd. ReqId:", reqId, "from", start, "to", end)
        ticker_event.set()
        if reqId == len(tickers) - 1:
            hist_event.clear()

#####   wrapper function for reqPositions.   this function gives the current positions
    def position(self, account, contract, position, avgCost):
            super().position(account, contract, position, avgCost)
            dictionary = {"Account":account, "Symbol": contract.symbol, "SecType": contract.secType,
                          "Currency": contract.currency, "Position": position, "Avg cost": avgCost}
            if self.pos_df["Symbol"].str.contains(contract.symbol).any():
                self.pos_df.loc[self.pos_df["Symbol"]==contract.symbol,"Position"]= dictionary["Position"]
                self.pos_df.loc[self.pos_df["Symbol"]==contract.symbol,"Avg cost"]= dictionary["Avg cost"]
            else:
                self.pos_df = self.pos_df.append(dictionary, ignore_index=True)

#####   wrapper function for reqExecutions.   this function gives the executed orders                
    def execDetails(self, reqId, contract, execution):
        super().execDetails(reqId, contract, execution)
        #print("ExecDetails. ReqId:", reqId, "Symbol:", contract.symbol, "SecType:", contract.secType, "Currency:", contract.currency, execution)
        dictionary = {"ReqId":reqId, "PermId":execution.permId, "Symbol":contract.symbol, "SecType":contract.secType, "Currency":contract.currency, 
                      "ExecId":execution.execId, "Time":execution.time, "Account":execution.acctNumber, "Exchange":execution.exchange,
                      "Side":execution.side, "Shares":execution.shares, "Price":execution.price,
                      "AvPrice":execution.avgPrice, "cumQty":execution.cumQty, "OrderRef":execution.orderRef}
        self.execution_df = self.execution_df.append(dictionary, ignore_index=True)
                
#####   this function is operated when the function reqPnLSingle is called. this function gives the p&L of each Ticker
    def pnlSingle(self, reqId, pos, dailyPnL, unrealizedPnL, realizedPnL, value):
        super().pnlSingle(reqId, pos, dailyPnL, unrealizedPnL, realizedPnL, value)
        self.pos_pnl[reqId] = dailyPnL           

#### wrapper function for reqOpenOrders. this function gives the open orders
    def openOrder(self, orderId, contract, order, orderState):
        super().openOrder(orderId, contract, order, orderState)
        dictionary = {"PermId":order.permId, "ClientId": order.clientId, "OrderId": orderId, 
                      "Account": order.account, "Symbol": contract.symbol, "SecType": contract.secType,
                      "Exchange": contract.exchange, "Action": order.action, "OrderType": order.orderType,
                      "TotalQty": order.totalQuantity, "CashQty": order.cashQty, 
                      "LmtPrice": order.lmtPrice, "AuxPrice": order.auxPrice, "Status": orderState.status}
        self.order_df = self.order_df.append(dictionary, ignore_index=True)
        
    def inExec(self,ticker):
        if len(self.execution_df[self.execution_df["Symbol"]==ticker]) == 0:
            return 0
        else:
            return -1 
        
    def tickerAllOpenOrders(self,ticker):
        return len(self.order_df[self.order_df["Symbol"]==ticker])
        
        
####  this function declares the properties of the instrument. 
def usStk(symbol,sec_type="STK",currency="USD",exchange="ISLAND"):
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

####  this function declares market orders for cryptos 
def crypto_marketOrder(direction, cash_quantity):
    order = Order()
    order.tif = "IOC"
    order.action = direction
    order.orderType = "MKT"
    order.cashQty = cash_quantity
    return order

####  this function declares market orders for cryptos 
def crypto_limitOrder(direction, limit_price, quantity):
    order = Order()
    order.tif = "IOC"
    order.action = direction
    order.orderType = "LMT"
    order.lmtPrice = limit_price
    order.totalQuantity = quantity
    return order
 
####  this function declare market orders type. 
def marketOrder(direction,quantity):
    order = Order()
    order.action = direction
    order.orderType = "MKT"
    order.totalQuantity = quantity
    return order

####  this function declare BracketOrder orders type. 
def BracketOrder(parentOrderId, action, quantity, takeProfitLimitPrice, stopLossPrice):
    parent = Order()
    parent.orderId = parentOrderId
    parent.action = action
    parent.orderType = "MKT"
    parent.totalQuantity = quantity
    parent.transmit = False

    takeProfit = Order()
    takeProfit.orderId = parent.orderId + 1
    takeProfit.action = "SELL" if action == "BUY" else "BUY"
    takeProfit.orderType = "LMT"
    takeProfit.totalQuantity = quantity
    takeProfit.lmtPrice = takeProfitLimitPrice
    takeProfit.parentId = parentOrderId
    takeProfit.transmit = False

    stopLoss = Order()
    stopLoss.orderId = parent.orderId + 2
    stopLoss.action = "SELL" if action == "BUY" else "BUY"
    stopLoss.orderType = "STP"
    stopLoss.auxPrice = stopLossPrice
    stopLoss.totalQuantity = quantity
    stopLoss.parentId = parentOrderId
    stopLoss.transmit = True

    bracketOrder = [parent, takeProfit, stopLoss]
    return bracketOrder 

####  this function starts the streaming data of current ticker.
def streamSnapshotData(req_num,contract):
    """stream tick leve data"""
    app.reqMktData(reqId=req_num, 
                   contract=contract,
                   genericTickList="",
                   snapshot=False,
                   regulatorySnapshot=False,
                   mktDataOptions=[])

####  this function refreshes the order dataframe				   
def OrderRefresh(app):
    app.order_df = pd.DataFrame(columns=['PermId', 'ClientId', 'OrderId',
                                      'Account', 'Symbol', 'SecType',
                                      'Exchange', 'Action', 'OrderType',
                                      'TotalQty', 'CashQty', 'LmtPrice',
                                      'AuxPrice', 'Status'])
    app.reqOpenOrders()
    time.sleep(2)
    
def execRefresh(app):
    app.execution_df = pd.DataFrame(columns=['ReqId', 'PermId', 'Symbol',
                                      'SecType', 'Currency', 'ExecId',
                                      'Time', 'Account', 'Exchange',
                                      'Side', 'Shares', 'Price',
                                      'AvPrice', 'cumQty', 'OrderRef'])  
    app.reqExecutions(21, ExecutionFilter())
    time.sleep(2)
 
''' EXTRA CODE: ####  this function returns the required object of scanner class  
# def usStkScan(asset_type="STK",asset_loc="STK.NASDAQ",scan_code="HIGH_OPEN_GAP"):
#     scan_obj = ScannerSubscription() # See scanner.py in IBAPI folder for attributes that we can filter our scan by
#     scan_obj.numberOfRows = 10
#     scan_obj.instrument = asset_type
#     scan_obj.locationCode = asset_loc
#     scan_obj.scanCode = scan_code
#     scan_obj.marketCapAbove = 800000000 #IBAPI does not multiply the number with million
#     scan_obj.changeOpenPercAbove = 3 # Fom scanner_params.xlm
#     scan_obj.changeOpenPercBelow = 6 # Fom scanner_params.xlm
#     scan_obj.abovePrice = 15 # Fom scanner.py
#     scan_obj.openGapPercAbove = 5 # Fom scanner_params.xlm
#     return scan_obj
'''

def kill_switch(app):
    print("Kill Switch Activated!! Total day Pnl = {}".format(sum(app.pos_pnl.values())))
    app.reqGlobalCancel()
    app.reqIds(-1)
    time.sleep(2)
    order_id = app.nextValidOrderId
    pos_df = app.pos_df
    for ticker in pos_df["Symbol"]:
        quantity = pos_df[pos_df["Symbol"]==ticker]["Position"].values[0]
        if quantity > 0:
            app.placeOrder(order_id,usStk(ticker),marketOrder("SELL",quantity)) # EClient function to request contract details
        if quantity < 0:
            app.placeOrder(order_id,usStk(ticker),marketOrder("BUY",abs(quantity))) 
        order_id+=1
    print("Program Shutting Down!!")
    #exit()

# Fetches historical 5 min candles every at every 5 min interval (e.g. 8:45am/ 9:05pm)
def fetchHistorical(app):
    starttime = time.time()
    first_pass = True
    while not kill_event.is_set():
        hist_event.set()
        # Clears the hist_data
        app.hist_data = {}
        for ticker in tickers:
            ticker_event.clear()
            app.reqHistoricalData(reqId=tickers.index(ticker), 
                                  contract=crypto(ticker),
                                  endDateTime='',
                                  # Get 5 days worth of 15 min bar data if it's the first pass. If not, get past 1D worth of 5 min bars
                                  durationStr="5 D" if first_pass else "1 D", 
                                  barSizeSetting="15 mins" if first_pass else "5 mins", 
                                  whatToShow='ADJUSTED_LAST',
                                  useRTH=1, # Regular trading hours
                                  formatDate=1,
                                  keepUpToDate=0,
                                  chartOptions=[])
            ticker_event.wait()
            if first_pass:
                tot_vol = sum([candle["Volume"] for candle in app.hist_data[tickers.index(ticker)]]) # Sums up total volume of all candles for ticker
                num = len([candle["Volume"] for candle in app.hist_data[tickers.index(ticker)]]) # Gets average volume per 15 min candle
                app.av_volume[ticker] = int(tot_vol/(num*3)) # Get average volume per 5min candle extrapolated (divide by 3)
                # Records the high/low prices of the first 15 minutes
                app.hi_price[ticker] = app.hist_data[tickers.index(ticker)][-1]["High"] # The recorded high does not change anymore
                app.lo_price[ticker] = app.hist_data[tickers.index(ticker)][-1]["Low"] # The recorded low does not change anymore
        first_pass = False
        time.sleep(300 - ((time.time() - starttime) % 300.0)) # Runs every 5 minutes thereafter to get 5 min candles  

def dataDataframe(symbols,app):
    "returns extracted historical data in dataframe format"
    df_data = {}
    for ticker in tickers:
        df_data[ticker] = pd.DataFrame(app.hist_data[tickers.index(ticker)])
        df_data[ticker].set_index("Date",inplace=True)
    return df_data 
        
def openRangeBrkout(app):
    while not kill_event.is_set():
        for ticker in tickers:
            OrderRefresh(app)
            execRefresh(app)
            current_tot_pnl = sum(app.pos_pnl.values())
            [hour , minute] = time.strftime("%H %M").split() #getting local system time
            print ("local time - hour {} minute {} ".format(hour,minute))
            
            if current_tot_pnl > profit_limit or current_tot_pnl < loss_limit or ((int(hour) >= 22 and int(minute) > 30)):
                kill_event.set()
                kill_switch(app)
                continue
            
            # Apply execution conditions
            if app.inExec(ticker) == 0 and app.tickerAllOpenOrders(ticker) == 0 and not hist_event.is_set():
                last_volume = app.hist_data[tickers.index(ticker)][-1]["Volume"]
                # If latest bar's volume greater than 2x average volume, go next condition
                if 2*app.av_volume[ticker] < last_volume:
                    # If last price crosses recent bar's high price
                    if app.last_price[tickers.index(ticker)] > app.hi_price[ticker]:
                        print(f"Buy order for {ticker}, {app.last_price[tickers.index(ticker)]} has crossed high of {app.hi_price[ticker]}")
                        quantity = int(pos_size/app.last_price[tickers.index(ticker)])
                        tp_price = round(app.last_price[tickers.index(ticker)]*1.05,2)
                        sl_price = app.lo_price[ticker]
                        
                        app.reqIds(-1)
                        time.sleep(2)
                        order_id = app.nextValidOrderId
                        app.placeOrder(order_id, crypto(ticker), crypto_limitOrder("BUY", app.last_price, quantity))

                        # bracket = BracketOrder(order_id,"BUY",quantity,tp_price,sl_price)
                        # for o in bracket:
                        #     app.placeOrder(o.orderId, usStk(ticker), o)
                            
                            
                    if app.last_price[tickers.index(ticker)] < app.lo_price[ticker]:
                        print(f"Sell order for {ticker}, {app.last_price[tickers.index(ticker)]} has crossed low of {app.lo_price[ticker]}")
                        quantity = int(pos_size/app.last_price[tickers.index(ticker)])
                        tp_price = round(app.last_price[tickers.index(ticker)]*0.95,2)
                        sl_price = app.hi_price[ticker]
                        
                        app.reqIds(-1)
                        time.sleep(2)
                        order_id = app.nextValidOrderId
                        app.placeOrder(order_id, crypto(ticker), crypto_limitOrder("BUY", app.last_price, quantity))

                        # bracket = BracketOrder(order_id,"SELL",quantity,tp_price,sl_price)
                        # for o in bracket:
                        #     app.placeOrder(o.orderId, usStk(ticker), o)
                            
        time.sleep(15)
    
##### function to establish the websocket connection to TWS
def connection():
    app.run()

app = TradeApp()
app.connect(host='127.0.0.1', port=7497, clientId=25) #port 4002 for ib gateway paper trading/7497 for TWS paper trading

ConThread = threading.Thread(target=connection)
ConThread.start()
time.sleep(1)

''' EXTRA CODE: Initialize scanner function
# app.reqScannerSubscription(20,usStkScan(),[],[])
# time.sleep(5)

# app.cancelScannerSubscription(20)
'''

kill_event = threading.Event()
ticker_event = threading.Event()
hist_event = threading.Event()

print("Starting reqContractDetails ...")
for ticker in tickers:
    app.reqContractDetails(tickers.index(ticker),crypto(ticker))
    time.sleep(1)
    
print("Starting streamSnapshotData ...")
for ticker in tickers:
    streamSnapshotData(tickers.index(ticker),crypto(ticker))
    time.sleep(1)
    
print("Starting reqPnLSingle ...")
for ticker in tickers:
    app.reqPnLSingle(tickers.index(ticker), ib_acct, "", app.contract_id[ticker])
    time.sleep(1)

app.reqPositions()
time.sleep(1)
           
histdataTread = threading.Thread(target = fetchHistorical, args=(app,))
histdataTread.start()

#TODO: Wait for the historical data to load to finish first
#TODO: Can put the below line before the strategy starts
## Save historical data in a dataframe
historicalData = dataDataframe(tickers,app)

print(app.lo_price)
print(app.hi_price)


startegyThread = threading.Thread(target = openRangeBrkout, args =(app,))
startegyThread.start()

## Disconnect app, if not will have to change clientID under app.connect each time
# app.disconnect()


#%% Test if code above works
app.hist_data[0]
historicalData = dataDataframe(tickers,app)
print(app.hi_price)
print(app.hi_price["BTC"])
print(app.last_price)
print(app.last_price[1])
print(app.lo_price)

app.reqIds(-1)
order_id = app.nextValidOrderId
bracket = BracketOrder(order_id,"BUY",1000,2000,1775)
for o in bracket:
    app.placeOrder(o.orderId, usStk("Meta"), o)

order_id = app.nextValidOrderId
app.placeOrder(order_id, crypto("ETH"), crypto_marketOrder("BUY", 500000))
app.placeOrder(order_id, crypto(ticker), crypto_limitOrder("BUY", 55, 50))
time.sleep(5)

