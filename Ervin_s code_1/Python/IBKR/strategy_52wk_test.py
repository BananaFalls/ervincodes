"""
52-week high Breakout strategy implementation

Strategy logistics:
- Import current day shortlisted names
- Generate histogram to find high volume price levels for the past 10 days
- If price below high volume level, long when price crosses above --> Set trailing stop loss
- If price above high volume level and price within 2% of 52-week high, find intraday volume and long if it crosse that level or if it crosses 52-week high
- Send telegram message when it crosses an executable level

TODO:
    - Add other filters to scanner
    - Add telegram message signal function
    - Check if open order detection working
"""

from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract
from ibapi.order import Order
from ibapi.execution import *

import os
import time
import psycopg2
import threading
import pandas as pd

os.chdir('C:\\Users\\' + os.getlogin() + '\\Desktop\\Python\\IBKR_Udemy')
import config

# ------------------------------ Retrieve shortlisted names ----------------------------------

conn = psycopg2.connect(
    host=config.DB_HOST,
    database=config.DB_NAME,
    user=config.DB_USER,
    password=config.DB_PASS
)

## Retrieve it back into python
cursor = conn.cursor()

# Select the most recent 'shortlists' JSON string from the 'shortlist' table
cursor.execute("SELECT tickers FROM shortlist ORDER BY date DESC LIMIT 1") #TODO: Define today's date and get exact shortlist from yesterday night
result = cursor.fetchone()

if result:
    shortlist = result[0] # Retrieve the JSON string from the result
else:
    print("No 'shortlist' found.")
    exit() 
    
conn.close()

# Define tickers and corresponding 52-week highs
tickers = ["BTC", "ETH", "LTC", "MATIC", "BCH", "LINK", "UNI", "AAVE"]
highs_52wk = [31000, 2000, 1, 1, 1, 1, 1, 1]
# tickers = []
# highs_52wk = []
# for key in shortlist:
#     print(key)
#     tickers.append(shortlist[key][0])
#     highs_52wk.append(shortlist[key][2])

# -------------------------------------------- Define global variables ----------------------------------------------
ib_acct = "DU5512278" #update the ib account (different from real account and paper account)
pos_size = 50000 # Position for each ticker will not be more than $3000
loss_limit = -1000000


# -------------------------------------------- Define TradingApp Class ----------------------------------------------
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
        self.data = {}                # Sample: {0:[{"date": __, "open": __, }, {}, {}, {}], 1:[{}, {}, {}]}  
        self.contract_id = {}         # Need contract ID to get position level PnL. Sample: {"AAPL": 1234, "INTC": 4567}
        self.pos_pnl = {}             # Saves position level PnL. Sample: {0:737, 1:900} --> In dollars
        self.vol_profile = {}         # Stores a dictionary of dataframes for each ticker in shortlist
        self.vol_high = {}            # Stores price at which high volume was done {reqId: price} Sample: {0: 96.72, 1: 25.25}
        self.last_price = {}          # Used with tickPrice function to stream live prices


    # Wrapper function for reqContractDetails. this function gives the contract ID for a given contract to be used in requesting PnL.
    def contractDetails(self, reqId, contractDetails):
        string = str(contractDetails.contract).split(",") # contractDetails.contract gives only the first line of the entire contract details quote
        if string[1] not in self.contract_id:
            self.contract_id[string[1]] = string[0]
    
    # This function is operated when the function reqPnLSingle is called. this function gives the p&L of each Ticker
    def pnlSingle(self, reqId, pos, dailyPnL, unrealizedPnL, realizedPnL, value):
        super().pnlSingle(reqId, pos, dailyPnL, unrealizedPnL, realizedPnL, value)
        print("Daily PnL Single. ReqId:", reqId)        
        self.pos_pnl[reqId] = dailyPnL  
        
    # def historicalData(self, reqId, bar):
    #     if reqId not in self.data:
    #         self.data[reqId] = [{"Date":bar.date,"Open":bar.open,"High":bar.high,"Low":bar.low,"Close":bar.close,"Volume":bar.volume}]
    #     else:
    #         self.data[reqId].append({"Date":bar.date,"Open":bar.open,"High":bar.high,"Low":bar.low,"Close":bar.close,"Volume":bar.volume})
    #     print("reqID:{}, date:{}, open:{}, high:{}, low:{}, close:{}, volume:{}".format(reqId,bar.date,bar.open,bar.high,bar.low,bar.close,bar.volume))
        
    # def historicalDataEnd(self, reqId, start, end): #Triggered automatically once historicalData function is completed
    #     super().historicalDataEnd(reqId, start, end)
    #     print("HistoricalDataEnd. ReqId:", reqId, "from", start, "to", end)
    #     event.set() 
    
    # reqHistogramData wrapper function. This function generates price levels and corresponding volume done
    def histogramData(self, reqId, items):  # print("HistogramData. ReqId:", reqId, "HistogramDataList:", "[%s]" % "; ".join(map(str, items)))   
        print(f"Processing histogram data for {tickers[reqId]}")
        
        histogram_data = pd.DataFrame(columns=["Price", "Size"])
        for item in items:
            new_row = {"Price": item.price, "Size": item.size} # Change to "Size": float(item.size)
            histogram_data = pd.concat([histogram_data, pd.DataFrame([new_row])], ignore_index=True)
        
        histogram_data['Size'] = pd.to_numeric(histogram_data['Size'])
        max_vol_price = histogram_data.loc[histogram_data['Size'].idxmax(), 'Price']
        
        self.vol_high[reqId] = max_vol_price
        self.vol_profile[reqId] = pd.DataFrame(histogram_data)
    
    # reqMktData Wrapper function. this function handles streaming market data  (last current price)
    def tickPrice(self, reqId, tickType, price, attrib):    
        super().tickPrice(reqId, tickType, price, attrib)
        if tickType == 4:
            self.last_price[reqId] = price
            # print(f"{tickers[reqId]}:", price)# reqId, "tickType:", tickType, "Price:", price)
    """See https://interactivebrokers.github.io/tws-api/tick_types.html for tick types that you want to stream"""
    
    # reqIds wrapper function. This function manages the Order ID.
    def nextValidId(self, orderId):
        super().nextValidId(orderId)
        self.nextValidOrderId = orderId
        print("NextValidId:", orderId)
    
    # reqPositions Wrapper function. This function gives the current positions
    def position(self, account, contract, position, avgCost):
        super().position(account, contract, position, avgCost)
        dictionary = {"Account":account, "Symbol": contract.symbol, "SecType": contract.secType,
                      "Currency": contract.currency, "Position": position, "Avg cost": avgCost}
        if self.pos_df["Symbol"].str.contains(contract.symbol).any():
            self.pos_df.loc[self.pos_df["Symbol"]==contract.symbol,"Position"]= dictionary["Position"]
            self.pos_df.loc[self.pos_df["Symbol"]==contract.symbol,"Avg cost"]= dictionary["Avg cost"]
        else:
            self.pos_df = self.pos_df.append(dictionary, ignore_index=True)
    
    # reqOpenOrders wrapper function. This function gives the open orders
    def openOrder(self, orderId, contract, order, orderState):
        super().openOrder(orderId, contract, order, orderState)
        print(contract.symbol)
        dictionary = {"PermId":order.permId, "ClientId": order.clientId, "OrderId": orderId, 
                      "Account": order.account, "Symbol": contract.symbol, "SecType": contract.secType,
                      "Exchange": contract.exchange, "Action": order.action, "OrderType": order.orderType,
                      "TotalQty": order.totalQuantity, "CashQty": order.cashQty, 
                      "LmtPrice": order.lmtPrice, "AuxPrice": order.auxPrice, "Status": orderState.status}
        self.order_df = self.order_df.append(dictionary, ignore_index=True)
        
    # reqExecutions wrapper function. This function gives the executed orders                
    def execDetails(self, reqId, contract, execution):
        super().execDetails(reqId, contract, execution)
        #print("ExecDetails. ReqId:", reqId, "Symbol:", contract.symbol, "SecType:", contract.secType, "Currency:", contract.currency, execution)
        dictionary = {"ReqId":reqId, "PermId":execution.permId, "Symbol":contract.symbol, "SecType":contract.secType, "Currency":contract.currency, 
                      "ExecId":execution.execId, "Time":execution.time, "Account":execution.acctNumber, "Exchange":execution.exchange,
                      "Side":execution.side, "Shares":execution.shares, "Price":execution.price,
                      "AvPrice":execution.avgPrice, "cumQty":execution.cumQty, "OrderRef":execution.orderRef}
        self.execution_df = self.execution_df.append(dictionary, ignore_index=True)
    
    """Used in this strategy to ensure there's no open order or any executed order on the same stock"""
    
    # Function to check if a given ticker exists in the execution dataframe    
    def inExec(self,ticker): 
        if len(self.execution_df[self.execution_df["Symbol"]==ticker]) == 0:
            return 0
        else:
            return -1 # Means a trade has been executed before and we're now not interested in the ticker anymore

    # Get number of open orders for a given ticker
    def tickerAllOpenOrders(self,ticker):
        return len(self.order_df[self.order_df["Symbol"]==ticker])

# ----------------------------------------------- Define supporting functions ------------------------------------------------
def websocket_con():
    app.run()

""" Contract type definition """        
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

def HKstk(symbol,sec_type="STK",currency="HKD",exchange="SEHK"):
    contract = Contract()
    contract.symbol = symbol
    contract.secType = sec_type
    contract.currency = currency
    contract.exchange = exchange
    return contract

""" Market data functions"""
# def histData(req_num,contract,duration,candle_size, dataType='ADJUSTED_LAST'):
#     """extracts historical data"""
#     app.reqHistoricalData(reqId=req_num, 
#                           contract=contract,
#                           endDateTime='',
#                           durationStr=duration,
#                           barSizeSetting=candle_size,
#                           whatToShow=dataType,
#                           useRTH=1,
#                           formatDate=1,
#                           keepUpToDate=0,
#                           chartOptions=[])	 # EClient function to request contract details

def histogram(req_num, contract, duration):
    """extracts histogram data"""
    app.reqHistogramData(tickerId=req_num, contract=contract, useRTH=1, timePeriod=duration)
    
# This function starts the streaming data of current ticker.
def streamSnapshotData(req_num,contract):
    app.reqMktData(reqId=req_num, 
                   contract=contract,
                   genericTickList="",
                   snapshot=False,
                   regulatorySnapshot=False,
                   mktDataOptions=[])


""" Order type functions """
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

""" Account management functions"""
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

""" Execution functions """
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
                app.placeOrder(order_id,crypto(ticker),marketOrder("SELL",quantity)) # EClient function to request contract details
            if quantity < 0:
                app.placeOrder(order_id,crypto(ticker),marketOrder("BUY",abs(quantity))) 
            order_id+=1
        print("Program Shutting Down!!")
        exit() #Use sys.exit() for console execution, exit() for spyder IDE. Remember to import sys if you want to exit the whole console

def Breakout(app):
    """Strategy notes
    1. Check whether kill switch activated
    2. Check whether ticker has open orders or open positions
    3. Check last price of ticker and compare against the volume profile and 52-week highs for execution cues
    4. If price breached, check volume of the current ticker
    """
    while not kill_event.is_set(): # To make sure PnL treshold for the day is not breached
        for ticker in tickers:
            OrderRefresh(app) # Get updated list of open orders
            execRefresh(app) # Get position PnL dictionary
            current_tot_pnl = sum(app.pos_pnl.values()) # Get sum of all PnL of each individual tickers
            
            # Activate kill switch if conditions below met            
            if current_tot_pnl < loss_limit: 
                kill_event.set()
                kill_switch(app)
                continue
            
            if app.inExec(ticker) == 0 and app.tickerAllOpenOrders(ticker) == 0:# and not hist_event.is_set(): # hist_event.is_set() makes sure while you are updating historical_data dataframe, the strategy below will not run yet
                
                # If price above volume area or 52-week high, long it
                if app.last_price[tickers.index(ticker)] > highs_52wk[tickers.index(ticker)] or \
                    app.last_price[tickers.index(ticker)] > app.vol_high[tickers.index(ticker)]: # If price is above the treshold high price
                    print(f"\nLast price of {tickers[tickers.index(ticker)]}: {app.last_price[tickers.index(ticker)]} crossed above its 52-week high of {highs_52wk[tickers.index(ticker)]}")
                    quantity = int(pos_size/app.last_price[tickers.index(ticker)])
                    tp_price = round(app.last_price[tickers.index(ticker)]*1.02,2) # Make sure the price is rounded appropriately becuase exchanges will reject if it's wrong
                    sl_price = round(app.last_price[tickers.index(ticker)]*0.99,2) # Stop loss is the low of the initial 15min candle
                    
                    # Generate new orderID and place bracket order
                    app.reqIds(-1)
                    time.sleep(2)
                    order_id = app.nextValidOrderId
                    bracket = BracketOrder(order_id,"BUY",quantity,tp_price,sl_price)
                    for o in bracket:
                        app.placeOrder(o.orderId, usStk("Meta"), o) # Args: OrderID, Contract, Order info
                            
        time.sleep(10)


# ---------------- Multi-Thread logic ----------------------------
app = TradeApp()
app.connect(host='127.0.0.1', port=7497, clientId=23) #port 4002 for ib gateway paper trading/7497 for TWS paper trading
con_thread = threading.Thread(target=websocket_con, daemon=True)
con_thread.start()
time.sleep(1) # some latency added to ensure that the connection is established

kill_event = threading.Event() # Object to activate/deactivate kill-switch
# event = threading.Event()


# ------------- Preliminary functions -------------------------------
# Get previous high volume levels
for ticker in tickers:
    histogram(tickers.index(ticker),crypto(ticker), '10 days')
    time.sleep(2)

print("Starting reqContractDetails ...")
for ticker in tickers:
    app.reqContractDetails(tickers.index(ticker),crypto(ticker))
    time.sleep(0.2)

print("Starting streamSnapshotData ...")
for ticker in tickers:
    streamSnapshotData(tickers.index(ticker),crypto(ticker))
    time.sleep(1)
    
# print("Starting reqPnLSingle ...")
# for ticker in tickers:
#     app.reqPnLSingle(tickers.index(ticker), ib_acct, "", app.contract_id[ticker])
#     time.sleep(1)

app.reqPositions()
time.sleep(1)

# ------------------ Start of main script --------------------
startegyThread = threading.Thread(target = Breakout, args =(app,))
startegyThread.start() # Thread to run openRangeBrkout strategy

app.tickerAllOpenOrders('META')
app.inExec('BTC')
app.order_df
app.reqAllOpenOrders()


#%%
print(app.vol_profile)
print(app.vol_high)
print(app.last_price[0])

#################################################################################################

for ticker in tickers:
    event.clear() #Clear the event flag
    histData(tickers.index(ticker),crypto(ticker),'10 D', '1 min')
    event.wait() #Wait for the event flag to be set, which is done in the historicalDataEnd EWrapper function
    
###################storing trade app object in dataframe#######################
def dataDataframe(symbols,TradeApp_obj):
    "returns extracted historical data in dataframe format"
    df_data = {}
    for symbol in symbols:
        df_data[symbol] = pd.DataFrame(TradeApp_obj.data[symbols.index(symbol)])
        df_data[symbol].set_index("Date",inplace=True)
    return df_data

# extract and store historical data in dataframe
historicalData = dataDataframe(tickers,app)

#%%

# histogram(102,crypto('BTC'), '10 days')

len(app.vol_profile)
len(app.vol_high)

for ticker in app.vol_profile:
    df = app.vol_profile[ticker]
    df['Size'] = pd.to_numeric(df['Size'])
    print(df.loc[df['Size'].idxmax(), 'Price'])

df = app.vol_profile[100]
df = df.sort_values('Price')

volume = df['Size'][:1500]
close = df['Price'][:1500]

px.histogram(df, x='Size', y='Price', nbins=150, orientation='h').show()

plt.hist2d(volume, close, bins=(150, 80))  # Adjust the number of bins as needed
plt.xlabel('Price')
plt.ylabel('Size')
plt.title('Size Histogram at Each Price Level')
# plt.colorbar()
plt.show()

plt.barh(close, volume, height=0.5)
plt.xlabel('Size')
plt.ylabel('Price')
plt.title('Histogram')
plt.show()

max_size =  float(app.vol_profile[101]['Size'].max())
max_price = df.loc[df['Size'] == max_size, 'Price'].values[0]
