# -*- coding: utf-8 -*-
"""
IB API - Opening Range Breakout strategy implementation

Strategy logistics:
- Pick stocks which have gapped the most (Using scanner to automate)
- Use first 15 minute candel to determine the range and then trade on 5 min candles
- Signal -> current price crosses the limits with a spike in volume (>2x avg vol)
- Set a Bracket order - Market order as the parent order
- Take profit level = 5%; stop loss level = range limit in the opposite direciton
- Maximum one trade per ticker; We stop trading the ticker if it hits stop loss or take profit

Misc notes:
- Code is run at 9:35 exactly to make sure that the first 5 min bar has been developed
- fetchHistorical runs every 5 mins and openRangeBrkout runs every 15 secs
- Event flags are used to tell other threads what is currently going on and to wait for certain functions to complete before moving on
- Logical flow of event flags:
    Clear ticker_event flag before fetching any historical data 
    Run reqHistoricalData function which could take up to a random number of seconds to extract candles 
    No code continues as there is a ticker_event.wait() function to halt the program
    historicalDataEnd function tells us when the extraction has been done for a particular ticker, setting ticker_event flag to TRUE
    Program continues running
"""

from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract
from ibapi.order import Order
from ibapi.execution import *
import pandas as pd
import time
import threading

ib_acct = "DU2296545" #update the ib account (different from real account and paper account)
tickers = ["CALT","CNTY","CYBE","RAIN"] #pick tickers with highest gap up or gap down
pos_size = 3000 # Position for each ticker will not be more than $3000
profit_limit = 1000
loss_limit = -500

class TradeApp(EWrapper, EClient):
    def __init__(self):
        EClient.__init__(self, self)
        # Create dataframes for positions, orders, and executed orders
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
    """See https://interactivebrokers.github.io/tws-api/tick_types.html for tick types that you want to stream"""
                     
 ####  wrapper function for reqIds. this function manages the Order ID.
    def nextValidId(self, orderId):
        super().nextValidId(orderId)
        self.nextValidOrderId = orderId
        print("NextValidId:", orderId)

#####   wrapper function for reqContractDetails. this function gives the contract ID for a given contract to be used in requesting PnL.
    def contractDetails(self, reqId, contractDetails):
        string = str(contractDetails.contract).split(",") # contractDetails.contract gives only the first line of the entire contract details quote
        if string[1] not in self.contract_id:
            self.contract_id[string[1]] = string[0]

#####   wrapper function for reqHistoricalData. this function gives the candle historical data
    def historicalData(self, reqId, bar):
        if reqId not in self.hist_data:
            self.hist_data[reqId] = [{"Date":bar.date,"Open":bar.open,"High":bar.high,"Low":bar.low,"Close":bar.close,"Volume":bar.volume}]
        else:
            self.hist_data[reqId].append({"Date":bar.date,"Open":bar.open,"High":bar.high,"Low":bar.low,"Close":bar.close,"Volume":bar.volume})
        print("reqID:{}, date:{}, open:{}, high:{}, low:{}, close:{}, volume:{}".format(reqId,bar.date,bar.open,bar.high,bar.low,bar.close,bar.volume))

    # This function triggers when historical data extraction is completed      
    def historicalDataEnd(self, reqId, start, end):
        super().historicalDataEnd(reqId, start, end)
        print("HistoricalDataEnd. ReqId:", reqId, "from", start, "to", end)
        ticker_event.set()
        if reqId == len(tickers) - 1: # If reqID is the last ticker
            hist_event.clear() # Clears hist_event flag only after all tickers' histData has been extracted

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
    
    """Used in this strategy to ensure there's no open order or any executed order on the same stock"""
                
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
    
    # Function to check if a given ticker exists in the execution dataframe    
    def inExec(self,ticker): 
        if len(self.execution_df[self.execution_df["Symbol"]==ticker]) == 0:
            return 0
        else:
            return -1 # Means a trade has been executed before and we're now not interested in the ticker anymore
   
    # Get number of open orders for a given ticker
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

def forex(symbol, sec_type="CASH", exchange="IDEALPRO"):
    contract = Contract() #See contract.py for info. Right click on TWS and go to Financial info
    contract.symbol = symbol.split('.')[0] 
    contract.secType = sec_type 
    contract.currency = symbol.split('.')[1] 
    contract.exchange = exchange 
    return contract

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
    app.reqMktData(reqId=req_num, 
                   contract=contract,
                   genericTickList="",
                   snapshot=False,
                   regulatorySnapshot=False,
                   mktDataOptions=[])

####  this function refreshes the order dataframe				   
def OrderRefresh(app): # Overrides with a blank dataframe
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
    
def kill_switch(app):
        print("Kill Switch Activated!! Total day Pnl = {}".format(sum(app.pos_pnl.values())))
        app.reqGlobalCancel() # Be mindful that this cancels all open orders in TWS, including any manual orders you have entered 
        app.reqIds(-1)
        time.sleep(2)
        order_id = app.nextValidOrderId
        pos_df = app.pos_df
        # For each ticker, if there are positions, close them
        for ticker in pos_df["Symbol"]:
            quantity = pos_df[pos_df["Symbol"]==ticker]["Position"].values[0]
            if quantity > 0:
                app.placeOrder(order_id,usStk(ticker),marketOrder("SELL",quantity)) # EClient function to request contract details
            if quantity < 0:
                app.placeOrder(order_id,usStk(ticker),marketOrder("BUY",abs(quantity))) 
            order_id+=1
        print("Program Shutting Down!!")
        #sys.exit() --> Remember to import sys if you want to exit the whole console

def fetchHistorical(app):
    starttime = time.time()
    first_pass = True
    while not kill_event.is_set(): # Stop running when kill-switch event is activated
        hist_event.set() # Set hist_event flag as true to tell the system that we are currently extracting data
        app.hist_data = {} # Refresh historical data dictionary
        for ticker in tickers:
            ticker_event.clear()
            app.reqHistoricalData(reqId=tickers.index(ticker), # Use index of ticker list as reqId
                                  contract=usStk(ticker),
                                  endDateTime='',
                                  durationStr="5 D" if first_pass else "1 D", # Get 5 days data on the first pass-through because we want avg volume
                                  barSizeSetting="15 mins" if first_pass else "5 mins", # Get 15min bar on the first pass compared to other passes
                                  whatToShow='ADJUSTED_LAST',
                                  useRTH=1,
                                  formatDate=1,
                                  keepUpToDate=0,
                                  chartOptions=[])
            ticker_event.wait() # Waits until ticker_event flag is set to TRUE. This is set in the historicalDataEnd function
            if first_pass:
                tot_vol = sum([candle["Volume"] for candle in app.hist_data[tickers.index(ticker)]]) # Get TOTAL VOLUME for a given ticker
                num = len([candle["Volume"] for candle in app.hist_data[tickers.index(ticker)]]) # Get NUMBER OF BARS for ticker
                app.av_volume[ticker] = int(tot_vol/(num*3)) # Use num*3 to be able to equally compare future 5 min candles with historical 15min candles
                app.hi_price[ticker] = app.hist_data[tickers.index(ticker)][-1]["High"] # Last bar when generated at 9:45am will be the first bar of current day, hence using [-1]
                app.lo_price[ticker] = app.hist_data[tickers.index(ticker)][-1]["Low"]
        first_pass = False
        time.sleep(300 - ((time.time() - starttime) % 300.0))   # Gives the entire function a 5 minute window  
    
    """first_pass provisioned because on the first pass, we need to collect more data than other passes, such as avg volume, high, low"""
        
def openRangeBrkout(app):
    """Strategy notes
    1. Check whether kill switch activated
    2. Check whether ticker has open orders or open positions
    3. Check last price of ticker and compare against the hi/lo of the range
    4. If price breached, check volume of the current ticker
    """
    while not kill_event.is_set(): # To make sure PnL treshold for the day is not breached
        for ticker in tickers:
            OrderRefresh(app) # Get updated list of open orders
            execRefresh(app) # Get position PnL dictionary
            current_tot_pnl = sum(app.pos_pnl.values()) # Get sum of all PnL of each individual tickers
            [hour , minute] = time.strftime("%H %M").split() # Getting local system time
            print ("local time - hour {} minute {} ".format(hour,minute))
            
            # Activate kill switch if conditions below met            
            if current_tot_pnl > profit_limit or current_tot_pnl < loss_limit or ((int(hour) >= 22 and int(minute) > 30)): # Hour 22 and Minute 30 corresponds to 4:30pm New York time
                kill_event.set()
                kill_switch(app)
                continue
            
            # Check if there are any executed OR open orders for this ticker 
            if app.inExec(ticker) == 0 and app.tickerAllOpenOrders(ticker) == 0 and not hist_event.is_set(): # hist_event.is_set() makes sure while you are updating historical_data dataframe, the strategy below will not run yet
                last_volume = app.hist_data[tickers.index(ticker)][-1]["Volume"] # Gets volume of most recent 5 min candle
                if 2*app.av_volume[ticker] < last_volume: # If last volume is more than 2x average volume
                    if app.last_price[tickers.index(ticker)] > app.hi_price[ticker]: # If price is above the treshold high price
                        quantity = int(pos_size/app.last_price[tickers.index(ticker)])
                        tp_price = round(app.last_price[tickers.index(ticker)]*1.05,2) # Make sure the price is rounded appropriately becuase exchanges will reject if it's wrong
                        sl_price = app.lo_price[ticker] # Stop loss is the low of the initial 15min candle
                        
                        # Generate new orderID and place bracket order
                        app.reqIds(-1)
                        time.sleep(2)
                        order_id = app.nextValidOrderId
                        bracket = BracketOrder(order_id,"BUY",quantity,tp_price,sl_price)
                        for o in bracket:
                            app.placeOrder(o.orderId, usStk(ticker), o) # Args: OrderID, Contract, Order info
                            
                            
                    if app.last_price[tickers.index(ticker)] < app.lo_price[ticker]:
                        quantity = int(pos_size/app.last_price[tickers.index(ticker)])
                        tp_price = round(app.last_price[tickers.index(ticker)]*0.95,2)
                        sl_price = app.hi_price[ticker]
                        
                        app.reqIds(-1)
                        time.sleep(2)
                        order_id = app.nextValidOrderId
                        bracket = BracketOrder(order_id,"SELL",quantity,tp_price,sl_price)
                        for o in bracket:
                            app.placeOrder(o.orderId, usStk(ticker), o) 
                            
        time.sleep(15)
    
##### function to establish the websocket connection to TWS
def connection():
    app.run()

app = TradeApp()
app.connect(host='127.0.0.1', port=7497, clientId=23) #port 4002 for ib gateway paper trading/7497 for TWS paper trading

ConThread = threading.Thread(target=connection)
ConThread.start()

kill_event = threading.Event() # Object to activate/deactivate kill-switch
ticker_event = threading.Event() # Event that will be triggerred after the hist data extraction for an individual ticker has been completed
hist_event = threading.Event() 

# Before running threads below, we need to ensure that 1) You get contract details 2) Streaming prices has begun 3) PnL streaming has begun
for ticker in tickers:
    app.reqContractDetails(tickers.index(ticker),usStk(ticker))
    time.sleep(2)
    streamSnapshotData(tickers.index(ticker),usStk(ticker))
    time.sleep(2)
    app.reqPnLSingle(tickers.index(ticker), ib_acct, "", app.contract_id[ticker])
    time.sleep(2)

app.reqPositions()
time.sleep(1)
    
histdataTread = threading.Thread(target = fetchHistorical, args=(app,))
histdataTread.start() # Thread to fetch historical data
    
startegyThread = threading.Thread(target = openRangeBrkout, args =(app,))
startegyThread.start() # Thread to run openRangeBrkout strategy
