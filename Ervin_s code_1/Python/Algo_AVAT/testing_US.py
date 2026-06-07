# -*- coding: utf-8 -*-
"""
Created on Tue Aug 22 23:43:01 2023

@author: ervin

Strategy logistics:
1 Scan for AVAT names every minute after first 10 minutes of market open elapsed
-> Scrape TV AVAT 
-> Scrape finviz
-> Use TWS scanner
* Can store in csv and keep adding non-duplicates
2. Extract periodically from csv
3. Filter further based on below criteria:
    - Price > $X ($2): From TV screen
    - Above 200DMA: From TV screen 
    - Positive for the day: Live calculation based on TWS quotes 
    - Below x% gainer (4%): Live calculation based on TWS quotes
    - Higher than $x notional or x volume done: Live calculation based on TWS quotes
    - Full day range not > X% (7%): Live calculation based on TWS quotes
    
4. Buy on break of most done level/ or day high
"""
#TODO: Include histogram

import os
import re
import time
import datetime as dt
import threading
import pandas as pd
import concurrent.futures
from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract
from ibapi.order import Order
from ibapi.execution import *

# current_directory = "C:\\Users\\oasis\\Desktop\\Python\\AlgoTrading\\AVAT"  # For testing purposes on Aus desktop
# current_directory = "C:\\Users\\ervin\\Documents\\Projects\\AlgoStrats\\AVAT"  # For testing purposes on surface laptop
# current_directory = "C:\\Users\\Jeremyojy\\Desktop\\Python\\Algo_AVAT"  # For testing purposes on OAC Desktop
current_directory = "C:\\Users\\ervin\\Desktop\\Python\\AlgoStrats\\AVAT"  # For testing purposes on Home Desktop
os.chdir(current_directory)


## For actual script execution
# current_directory = os.path.dirname(__file__) # For actual script execution
# os.chdir(current_directory)

'''
Define TradeApp class
'''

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
        self.init_hist_data = {} # Sample: {0:[{"date": __, "open": __, }, {}, {}, {}], 1:[{}, {}, {}]}   
        self.histogram_data = {}
        self.last_price = {} # Used with tickPrice function to stream live prices
        self.previous_close = {} # Used with tickPrice function to stream live prices
        self.day_hi = {} # To save day high extracted from tickPrice function below
        self.day_lo = {} # To save day low extracted from tickPrice function below
        self.volume = {} # To save volume extracted from tickSize function below
        self.pos_pnl = {} # Saves position level PnL. Sample: {0:737, 1:900} --> In dollars
        self.contract_id = {} # Need contract ID to get position level PnL. Sample: {"AAPL": 1234, "INTC": 4567}
        
        self.tickers_lock = threading.Lock()  # Lock for managing access to unprocessed_tickers set
        self.processed_tickers = []
        self.unprocessed_tickers = []
        
        # For testing purposes
        self.last_executed_price = {}
        
    def marketDataType(self, reqId, marketDataType):
        super().marketDataType(reqId, marketDataType)
        # print("MarketDataType. ReqId:", reqId, "Type:", marketDataType)
        
    ''' Quotes definitions '''
    # Wrapper function for reqMktData. this function handles streaming market data  (last current price)
    def tickPrice(self, reqId, tickType, price, attrib):    
        super().tickPrice(reqId, tickType, price, attrib)
        # print("TickPrice. TickerId:", reqId, "tickType:", tickType, "Price:", price)
        if tickType == 68: # Stores last price in self.last_price
            self.last_price[reqId] = price 
        if tickType == 72: # Stores day high in self.day_hi
            self.day_hi[reqId] = price
        if tickType == 73: # Stores day low in self.day_lo
            self.day_lo[reqId] = price
        if tickType == 75: # Stores day low in self.day_lo
            self.previous_close[reqId] = price
    
    def tickSize(self, reqId, tickType, size):
        super().tickSize(reqId, tickType, size)
        # print("TickSize. TickerId:", reqId, "TickType:", tickType, "Size:", size)
        if tickType == 74: # Stores cumulative day volume in self.volume
            self.volume[reqId] = size
        # There's the option of last size: Tick ID #5
            
    # Wrapper function for reqContractDetails. This function gives the contract ID for a given contract to be used in requesting PnL.
    def contractDetails(self, reqId, contractDetails):
        string = str(contractDetails.contract).split(",")
        if string[1] not in self.contract_id:
            self.contract_id[string[1]] = string[0]
    
    ''' Market data definitions '''
    # Wrapper function for reqHistogramData
    def histogramData(self, reqId, items): 
        # print("HistogramData. ReqId:", reqId, "HistogramDataList:", "[%s]" % "; ".join(map(str, items)))
        self.histogram_data[reqId] = str(items) # Saves histogram data to dictionary
    
    ''' Positions/ Orders definitions '''   
    # Wrapper function for reqIds. this function manages the Order ID.
    def nextValidId(self, orderId):
        super().nextValidId(orderId)
        self.nextValidOrderId = orderId
        print("NextValidId:", orderId)     
        
    # Wrapper function for reqPositions. This function gives the current positions
    def position(self, account, contract, position, avgCost):
            super().position(account, contract, position, avgCost)
            dictionary = {"Account":account, "Symbol": contract.symbol, "SecType": contract.secType,
                          "Currency": contract.currency, "Position": position, "Avg cost": avgCost}
            if self.pos_df["Symbol"].str.contains(contract.symbol).any():
                self.pos_df.loc[self.pos_df["Symbol"]==contract.symbol,"Position"]= dictionary["Position"]
                self.pos_df.loc[self.pos_df["Symbol"]==contract.symbol,"Avg cost"]= dictionary["Avg cost"]
            else:
                self.pos_df = self.pos_df.append(dictionary, ignore_index=True)

    # Wrapper function for reqExecutions. This function gives the executed orders                
    def execDetails(self, reqId, contract, execution):
        super().execDetails(reqId, contract, execution)
        #print("ExecDetails. ReqId:", reqId, "Symbol:", contract.symbol, "SecType:", contract.secType, "Currency:", contract.currency, execution)
        dictionary = {"ReqId":reqId, "PermId":execution.permId, "Symbol":contract.symbol, "SecType":contract.secType, "Currency":contract.currency, 
                      "ExecId":execution.execId, "Time":execution.time, "Account":execution.acctNumber, "Exchange":execution.exchange,
                      "Side":execution.side, "Shares":execution.shares, "Price":execution.price,
                      "AvPrice":execution.avgPrice, "cumQty":execution.cumQty, "OrderRef":execution.orderRef}
        self.execution_df = self.execution_df.append(dictionary, ignore_index=True)
                
    # Wrapper function for reqPnLSingle. Whis function gives the p&L of each Ticker
    def pnlSingle(self, reqId, pos, dailyPnL, unrealizedPnL, realizedPnL, value):
        super().pnlSingle(reqId, pos, dailyPnL, unrealizedPnL, realizedPnL, value)
        self.pos_pnl[reqId] = dailyPnL           

    # Wrapper function for reqOpenOrders. this function gives the open orders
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

    def get_unprocessed_tickers(self):
        with self.tickers_lock:
            return list(self.unprocessed_tickers)

    def add_processed_ticker(self, ticker):
        with self.tickers_lock:
            self.processed_tickers.append(ticker)
    
    def remove_unprocessed_ticker(self, ticker):
        with self.tickers_lock:
            self.unprocessed_tickers.remove(ticker)
    
    def add_unprocessed_ticker(self, ticker):
        with self.tickers_lock:
            self.unprocessed_tickers.append(ticker)

'''
Define utility functions
'''

''' Get tickers funtion - Fetch at every [minute + 10s] mark'''
def get_tickers(market, screen, interval):
    global df
    global tickers
    
    print(f"[{dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] ----------- Initiating Ticker Scraper -----------")
    while True:
        # Find next 10 second mark
        current_time = time.localtime()
        if current_time.tm_sec < interval:
            seconds_until_next_interval = interval - current_time.tm_sec   
        elif current_time.tm_sec >= interval:
            seconds_until_next_interval = 60 + interval - current_time.tm_sec
        
        print(f"\nExecuting next scrape in {seconds_until_next_interval} seconds")
        
        # Sleep till next 10 sec mark
        time.sleep(seconds_until_next_interval)
        
        current_time = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        # Sort .csv file and extract tickers
        file_dir = os.path.join(current_directory, f'screens\\{market}_{screen}.csv')
        df = pd.read_csv(file_dir) # Extract raw list
        
        # Filter raw list for tradeable criteria
        df = df[df['Exchange'] == 'NASDAQ']
        df = df[df['Relative Volume at Time'] > 1] # Filter for only NASDAQ stocks
        df = df[df['Price'] > 2]            # Filter for Price > $2
        df['Above 200DMA'] = df['Price'] >= df['Simple Moving Average (200)'] # Create column, TRUE if price > 200DMA, FALSE if not
        df = df.sort_values(by=['Above 200DMA', 'Relative Volume at Time'], ascending=[False, False])
        tickers = df['Ticker'][:50].tolist()
        
        # At every extraction, check if there are new tickers
        processed_tickers = set(app.processed_tickers)
        new_tickers = set(tickers) - processed_tickers
        new_tickers = list(new_tickers)
        app.unprocessed_tickers.extend(new_tickers)

        if app.unprocessed_tickers:
            print(f"\n[{current_time}] Processing new tickers: {app.unprocessed_tickers}")
            
            with open('script_output/tickers_US.txt', 'a') as f:
                tickers_str = ','.join([f'NASDAQ:{ticker}' for ticker in app.unprocessed_tickers])
                f.write(tickers_str + '\n')
                    
            with open('script_output/output.txt', 'a') as f:
                print(f"\n[{current_time}] New tickers: {app.unprocessed_tickers}", file = f)       

            # Start streaming quotes for any new tickers from IBKR 
            stream_finish_event.clear()
            start_stream_thread = threading.Thread(target=start_stream, args=(app.unprocessed_tickers,))
            start_stream_thread.start() # Start streaming quotes for unprocessed tickers
            start_stream_thread.join() # Wait for start_stream to complete
            
            # Start filtering for execution signals
            stop_strategy_event.set() # Stop concurrent strategy implementation thread
            start_concurrent_Thread = threading.Thread(target = start_concurrent, args =(app.processed_tickers,)) # Start concurrent strategy implementation with new tickers
            start_concurrent_Thread.start()

''' Contract functions ''' 
def usStk(symbol,sec_type="STK",currency="USD",exchange="ISLAND"):
    contract = Contract()
    contract.symbol = symbol
    contract.secType = sec_type
    contract.currency = currency
    contract.exchange = exchange
    return contract

def hkStk(symbol,sec_type="STK",currency="HKD",exchange="SEHK"):
    contract = Contract()
    contract.symbol = symbol
    contract.secType = sec_type
    contract.currency = currency
    contract.exchange = exchange
    return contract

def jpStk(symbol,sec_type="STK",currency="JPY",exchange="TSEJ"):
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

''' Order functions '''
def crypto_marketOrder(direction, cash_quantity):
    order = Order()
    order.tif = "IOC"
    order.action = direction
    order.orderType = "MKT"
    order.cashQty = cash_quantity
    return order

def crypto_limitOrder(direction, limit_price, quantity):
    order = Order()
    order.tif = "IOC"
    order.action = direction
    order.orderType = "LMT"
    order.lmtPrice = limit_price
    order.totalQuantity = quantity
    return order
 
def marketOrder(direction,quantity):
    order = Order()
    order.action = direction
    order.orderType = "MKT"
    order.totalQuantity = quantity
    return order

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


''' Market Data functions '''
####  this function starts the streaming data of current ticker.

def streamSnapshotData(req_num,contract):
    """stream tick level data"""
    app.reqMktData(reqId=req_num, 
                   contract=contract,
                   genericTickList="",
                   snapshot=False, # Keep as FALSE if not will incur charges
                   regulatorySnapshot=False,
                   mktDataOptions=[])
    
# Starts requesting histogram data using reqHistogramData
def histogramData(req_num, contract, period):
    """extracts histogram data"""
    app.reqHistogramData(tickerId=req_num, 
                         contract=contract, 
                         useRTH=1, 
                         timePeriod=period)
    
def HistogramDataDF(tickers, TradeApp_obj):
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
    

''' Utility functions '''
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


''' 
Strategy functions 
'''  
def start_stream(tickers):
    unprocessed_tickers = list(tickers)
    for ticker in unprocessed_tickers:
        app.add_processed_ticker(ticker)
        app.remove_unprocessed_ticker(ticker)
        
        try:
            print(f"\nInitiating stream for {ticker}..")
            streamSnapshotData(app.processed_tickers.index(ticker), usStk(ticker))
            time.sleep(1)
        except Exception as e:
            print(f"Failed to start stream for {ticker} due to {str(e)}")
    
    stream_finish_event.set()

def execution_signals(app, reqId):
    #TODO: Stream price - Tickbytick (all last)/ tickPrice (RTVolume)
    # - Higher than $x notional or x volume done: Live calculation based on TWS quotes
    while not stop_strategy_event.is_set():
        # print(f"Ticker: {reqId}. Last price: {app.last_price[reqId]}")
        # print(f"Ticker: {reqId}. Day Range: {(app.day_hi[reqId]/ app.day_lo[reqId] * 100) - 1}")

        ## Define strategy triggers below
        # Filter: Stock is positive and < +4%
        # if (1.00 < app.last_price[reqId]/ app.previous_close[reqId] < 1.04) and \
        #     app.day_hi[reqId]/ app.day_lo[reqId] < 1.06 and \
        #         app.last_price > app.day_hi: # Filter: Day range < 7%
            
            # Generate order ticket
            
            # pass
        
        # current_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        # if app.last_price[reqId] >= app.day_hi[reqId]:
        #     print(f"\n[{current_time}] Last price of {app.processed_tickers[reqId]}: {app.last_price[reqId]} crossed above its high of {app.day_hi[reqId]}")
        # if app.last_price[reqId] <= app.day_lo[reqId]:
        #     print(f"\n[{current_time}] Last price of {app.processed_tickers[reqId]}: {app.last_price[reqId]} crossed below its low of {app.day_lo[reqId]}")


        # Test execution
        if app.last_price[reqId] >= app.day_hi[reqId]:
            current_time = (dt.datetime.now() - dt.timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S")
            if reqId not in app.last_executed_price:
                print(f"\n[{current_time}] Last price of {app.processed_tickers[reqId]}: {app.last_price[reqId]} crossed above its high of {app.day_hi[reqId]}")
                app.last_executed_price[reqId] = app.day_hi[reqId]

                with open('script_output/output.txt', 'a') as f:
                    print(f"\n[{current_time}] Last price of {app.processed_tickers[reqId]}: {app.last_price[reqId]} crossed above its high of {app.day_hi[reqId]}", file = f)   
                
            elif reqId in app.last_executed_price:
                if app.day_hi[reqId] != app.last_executed_price[reqId]:
                    print(f"\n[{current_time}] Last price of {app.processed_tickers[reqId]}: {app.last_price[reqId]} crossed above its high of {app.day_hi[reqId]}")
                    app.last_executed_price[reqId] = app.day_hi[reqId]
                    
                    with open('script_output/output.txt', 'a') as f:
                        print(f"\n[{current_time}] Last price of {app.processed_tickers[reqId]}: {app.last_price[reqId]} crossed above its high of {app.day_hi[reqId]}", file = f)
                        
            
        if app.last_price[reqId] <= app.day_lo[reqId]:
            current_time = (dt.datetime.now() - dt.timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S")
            if reqId not in app.last_executed_price:
                print(f"\n[{current_time}] Last price of {app.processed_tickers[reqId]}: {app.last_price[reqId]} crossed below its low of {app.day_lo[reqId]}")
                app.last_executed_price[reqId] = app.day_hi[reqId]
                
                with open('script_output/output.txt', 'a') as f:
                    print(f"\n[{current_time}] Last price of {app.processed_tickers[reqId]}: {app.last_price[reqId]} crossed below its low of {app.day_lo[reqId]}", file = f)   
                
            elif reqId in app.last_executed_price:
                if app.day_lo[reqId] != app.last_executed_price[reqId]:
                    print(f"\n[{current_time}] Last price of {app.processed_tickers[reqId]}: {app.last_price[reqId]} crossed below its low of {app.day_lo[reqId]}")
                    app.last_executed_price[reqId] = app.day_lo[reqId]
                    
                    with open('script_output/output.txt', 'a') as f:
                        print(f"\n[{current_time}] Last price of {app.processed_tickers[reqId]}: {app.last_price[reqId]} crossed below its low of {app.day_lo[reqId]}", file = f)       

        time.sleep(0.5) 
        
def start_concurrent(tickers):
    print("------ Initiating execution signals ------")
    stop_strategy_event.clear()
    while not stop_strategy_event.is_set():
        # with app.tickers_lock:  # Synchronize access to shared resource
        with concurrent.futures.ThreadPoolExecutor() as executor:
            # Start a separate thread for each ticker's price monitoring
            for ticker in tickers:
                executor.submit(execution_signals, app, app.processed_tickers.index(ticker))

# def openRangeBrkout(app):
#     while not kill_event.is_set():
#         for ticker in tickers:
#             OrderRefresh(app)
#             execRefresh(app)
#             current_tot_pnl = sum(app.pos_pnl.values())
#             [hour , minute] = time.strftime("%H %M").split() #getting local system time
#             print ("local time - hour {} minute {} ".format(hour,minute))
            
#             if current_tot_pnl > profit_limit or current_tot_pnl < loss_limit or ((int(hour) >= 22 and int(minute) > 30)):
#                 kill_event.set()
#                 kill_switch(app)
#                 continue
            
#             # Apply execution conditions
#             if app.inExec(ticker) == 0 and app.tickerAllOpenOrders(ticker) == 0 and not hist_event.is_set():
#                 last_volume = app.hist_data[tickers.index(ticker)][-1]["Volume"]
#                 # If latest bar's volume greater than 2x average volume, go next condition
#                 if 2*app.av_volume[ticker] < last_volume:
#                     # If last price crosses recent bar's high price
#                     if app.last_price[tickers.index(ticker)] > app.hi_price[ticker]:
#                         print(f"Buy order for {ticker}, {app.last_price[tickers.index(ticker)]} has crossed high of {app.hi_price[ticker]}")
#                         quantity = int(pos_size/app.last_price[tickers.index(ticker)])
#                         tp_price = round(app.last_price[tickers.index(ticker)]*1.05,2)
#                         sl_price = app.lo_price[ticker]
                        
#                         app.reqIds(-1)
#                         time.sleep(2)
#                         order_id = app.nextValidOrderId
#                         app.placeOrder(order_id, crypto(ticker), crypto_limitOrder("BUY", app.last_price, quantity))

#                         # bracket = BracketOrder(order_id,"BUY",quantity,tp_price,sl_price)
#                         # for o in bracket:
#                         #     app.placeOrder(o.orderId, usStk(ticker), o)
                            
                            
#                     if app.last_price[tickers.index(ticker)] < app.lo_price[ticker]:
#                         print(f"Sell order for {ticker}, {app.last_price[tickers.index(ticker)]} has crossed low of {app.lo_price[ticker]}")
#                         quantity = int(pos_size/app.last_price[tickers.index(ticker)])
#                         tp_price = round(app.last_price[tickers.index(ticker)]*0.95,2)
#                         sl_price = app.hi_price[ticker]
                        
#                         app.reqIds(-1)
#                         time.sleep(2)
#                         order_id = app.nextValidOrderId
#                         app.placeOrder(order_id, crypto(ticker), crypto_limitOrder("BUY", app.last_price, quantity))

#                         # bracket = BracketOrder(order_id,"SELL",quantity,tp_price,sl_price)
#                         # for o in bracket:
#                         #     app.placeOrder(o.orderId, usStk(ticker), o)
                            
#         time.sleep(15)


##### function to establish the websocket connection to TWS
def connection():
    app.run()
    
##########################################################################
'''
Main execution script
'''

''' Global variables '''
ib_acct = "DU5512278" #update the ib account (different from real account and paper account)
pos_size = 3000 # Position for each ticker will not be more than $3000
profit_limit = 1000
loss_limit = -500

market = 'america' 
screen = 'AVAT'
interval = 10 # If 10, it means that we'll pull tickers at every 10s mark (e.g. 10:01:10, 10:02:10)

''' Start program '''
# Start connection to TWS
app = TradeApp()
app.connect(host='127.0.0.1', port=7496, clientId=1) #port 4002 for ib gateway paper trading/7497 for TWS paper trading

ConThread = threading.Thread(target=connection)
ConThread.start()
time.sleep(1)

# Create event objects. By default, no flags set yet
kill_event = threading.Event() 
stop_strategy_event = threading.Event()
stream_finish_event = threading.Event()

app.reqMarketDataType(3)

current_date = dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
with open('script_output/tickers_US.txt', 'a') as f:
    f.write(current_date + '\n')

getTickers_Thread = threading.Thread(target = get_tickers, args =(market, screen, interval))
getTickers_Thread.start()

##########################################################################################################################################################



# print("Starting reqContractDetails ...")
# for ticker in tickers:
#     app.reqContractDetails(tickers.index(ticker),usStk(ticker))
#     time.sleep(1)
    
# print("Starting reqPnLSingle ...")
# for ticker in tickers:
#     app.reqPnLSingle(tickers.index(ticker), ib_acct, "", app.contract_id[ticker])
#     time.sleep(1)

# app.reqPositions()
# time.sleep(1)

# Tickers_Thread = threading.Thread(target = new_tickers, args =(app,))
# Tickers_Thread.start()

# ''' Initiate Strategy '''
# strategyThread = threading.Thread(target = strategy, args =(app,))
# strategyThread.start()

# time.sleep(10)

# stop_threads.set()


## Disconnect app, if not will have to change clientID under app.connect each time
# app.disconnect()

################  Get histogram data ####################################
# for ticker in tickers:
#     histogramData(tickers.index(ticker),crypto(ticker), '1 day')

# # Give program time to extract the data from IBKR
# while len(app.histogram_data) != len(tickers):
#     time.sleep(1) 

# # Get dictionary of dataframes for each ticker
# if len(app.histogram_data) == len(tickers):
#     hist_dfs = HistogramDataDF(tickers, app)

#     # Find the row with the largest size for each key
#     max_volume_df = {key: df.loc[df['Size'].idxmax()] for key, df in hist_dfs.items()}

# for ticker in tickers:
#     reqID = tickers.index(ticker)
#     maxVol = max_volume_df[reqID].Size
#     maxPrice = max_volume_df[reqID].Price
#     print(f"{ticker} did the most volume of {maxVol} at {maxPrice}")
##########################################################################


########## TESTING ##########################################################

# tickers = [] 
# tickers = ["BTC", "ETH", "LTC", "MATIC", "BCH", "LINK", "UNI", "AAVE"] 
app.processed_tickers
app.unprocessed_tickers
len(app.processed_tickers)
app.last_price
app.volume
app.day_hi
app.day_lo
app.previous_close
app.last_executed_price
# app.processed_tickers[5]

# len(app.processed_tickers)
# len(app.last_price)
# print(app.processed_tickers.index('LAUR'))

# for i in range(len(app.processed_tickers)):
#     ticker_index = i
#     print(f"{app.processed_tickers[ticker_index]} - Last price: {app.last_price[ticker_index]}")


# ticker = 'OLLI'
# ticker_index = app.processed_tickers.index(ticker)
# last_price = app.last_price[ticker_index]
# day_lo = app.day_lo[ticker_index]
# day_hi = app.day_hi[ticker_index]
# print(f"{ticker} - Last price: {last_price} | Day High: {day_hi} | Day Low: {day_lo}")
# print(app.day_hi[ticker_index])



# app.add_unprocessed_ticker("BTC")
# app.add_unprocessed_ticker("ETH")
# app.add_unprocessed_ticker("LTC")
# app.add_unprocessed_ticker("MATIC")
# app.add_unprocessed_ticker("AAVE")
# app.add_unprocessed_ticker("UNI")
# app.add_unprocessed_ticker("LINK")
# app.add_unprocessed_ticker("BCH")

# app.remove_unprocessed_ticker("BTC")



# if app.unprocessed_tickers:
#     print(f"Processing new tickers: {app.unprocessed_tickers}")

#     # Start streaming quotes for any new tickers from IBKR 
#     stream_finish_event.clear()
#     start_stream_thread = threading.Thread(target=start_stream, args=(app.unprocessed_tickers,))
#     start_stream_thread.start() # Start streaming quotes for unprocessed tickers
#     start_stream_thread.join() # Wait for start_stream to complete
    
#     # Start filtering for execution signals
#     stop_strategy_event.set() # Stop concurrent strategy implementation thread
#     start_concurrent_Thread = threading.Thread(target = start_concurrent, args =(app.processed_tickers,)) # Start concurrent strategy implementation with new tickers
#     start_concurrent_Thread.start()


# stop_threads.set()
# stop_threads.clear()
# if stop_threads.is_set():
#     print("Flag is set.")
# else:
#     print("Flag is not set.")


#%% Streaming to SQL
import sqlite3
import os
import time
import datetime as dt
import threading
from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract

class DatabaseHandler:
    def __init__(self, db_path):
        self.db_path = db_path
        self.conn = None

    def connect(self):
        self.conn = sqlite3.connect(self.db_path)
        self.conn.execute('PRAGMA journal_mode=WAL')  # Enable Write-Ahead Logging for better concurrency
        self.conn.execute('PRAGMA synchronous=NORMAL')  # Set synchronous mode for better performance

    def create_table(self, reqId):
        if self.conn:
            c = self.conn.cursor()
            c.execute(f"CREATE TABLE IF NOT EXISTS TICKER{reqId} (time DATETIME PRIMARY KEY, price REAL, size REAL)")
            self.conn.commit()

    def insert_data(self, reqId, data):
        if self.conn:
            c = self.conn.cursor()
            try:
                c.execute(f"INSERT INTO TICKER{reqId} (time, price, size) VALUES (?, ?, ?)", data)
                self.conn.commit()
            except Exception as e:
                print("Error inserting data:", e)
                self.conn.rollback()

    def close(self):
        if self.conn:
            self.conn.close()

# Modify your websocket_con function to use the DatabaseHandler class
def websocket_con(db_path):
    db_handler = DatabaseHandler(db_path)
    db_handler.connect()
    app = TradeApp(db_handler)
    app.run()

# Modify your TradeApp class to accept the DatabaseHandler instance
class TradeApp(EWrapper, EClient): 
    def __init__(self, db_handler):
        EClient.__init__(self, self) 
        self.db_handler = db_handler

    # ... other methods ...

    def tickByTickAllLast(self, reqId, tickType, time, price, size, tickAtrribLast, exchange, specialConditions):
        # ... existing code ...
        if tickType != 1:
            pass
        else:
            for ms in range(100):
                timestamp = (dt.datetime.fromtimestamp(time) + dt.timedelta(milliseconds=ms)).strftime("%Y%m%d %H:%M:%S.%f")
                vals = [timestamp, price, float(size)]
                self.db_handler.insert_data(reqId, vals)
                break

def crypto(symbol, sec_type="CRYPTO", currency="USD", exchange="PAXOS"):
    contract = Contract()
    contract.symbol = symbol
    contract.secType = sec_type
    contract.currency = currency
    contract.exchange = exchange
    return contract            

def streamData(req_num, contract):
    """stream tick leve data"""
    app.reqTickByTickData(reqId=req_num, 
                          contract=contract,
                          tickType="AllLast",
                          numberOfTicks=0,
                          ignoreSize=True)

def create_tables(db_path, tickers):
    db_handler = DatabaseHandler(db_path)
    db_handler.connect()

    for ticker in tickers:
        db_handler.create_table(tickers.index(ticker))

    db_handler.close()

# Directory where your code is located
current_directory = "C:\\Users\\Jeremyojy\\Desktop\\Python\\Algo_AVAT"

# Path to the SQLite database
db_path = os.path.join(current_directory, "streaming_data", "ticks.db")

# Start connection to TWS using websocket_con
app = TradeApp()
app.connect(host='127.0.0.1', port=4002, clientId=30)

# Create a lock to synchronize table creation
table_creation_lock = threading.Lock()

# # Function to create tables and pull new tickers
# def create_tables_and_pull_tickers():
#     # Ensure the create_tables function completes before proceeding
#     with table_creation_lock:
#         tickers = ["BTC", "ETH", "LTC", "MATIC", "BCH", "LINK", "UNI", "AAVE"]
#         create_tables(db_path, tickers)

#         # Start a new thread to pull tickers and insert data
#         ticker_thread = threading.Thread(target=pull_and_insert_data, args=(db_path, tickers))
#         ticker_thread.start()

# Start the websocket_con thread
ConThread = threading.Thread(target=websocket_con, args=(db_path,))
ConThread.start()
time.sleep(1)

tickers = ["BTC", "ETH"]#, "LTC", "MATIC", "BCH", "LINK", "UNI", "AAVE"] 

## Start the create_tables_and_pull_tickers function
# create_tables_and_pull_tickers()

with table_creation_lock:
    create_tables(db_path, tickers)

for ticker in tickers:
    streamData(tickers.index(ticker),crypto(ticker))
