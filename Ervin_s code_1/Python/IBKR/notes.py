from ibapi.client import EClient #Connects to TWS
from ibapi.wrapper import EWrapper #Translates info from TWS so that python can understand
from ibapi.contract import Contract
import threading
import time
import pandas as pd

class TradingApp(EClient, EWrapper): #Inheriting classes into our TradingApp class. Allows our class to inherit all the functions of both EWrapper and EClient classes
    def __init__(self):
        EClient.__init__(self,self)
        self.data = {} #Create an attribute for TradingApp class to store price data in a dictionary
    
    def historicalData(self, reqId, bar):
        if reqId not in self.data:
            self.data[reqId] = [{"Date":bar.date, "Open":bar.open, "High":bar.high, "Low":bar.low, "Close":bar.close, "Volume":bar.volume}] #Use list to easily convert into dataframe afterward
        if reqId in self.data:
            self.data[reqId].append({"Date":bar.date, "Open":bar.open, "High":bar.high, "Low":bar.low, "Close":bar.close, "Volume":bar.volume})
            
        print("reqID:{}, date:{}, open:{}, high:{}, low:{}, close:{}, volume:{}".format(reqId,bar.date, bar.open, bar.high, bar.low, bar.close, bar.volume)) #Prints that come out when function called
        
    # def error(self, reqId, errorCode, errorString, advancedOrderRejectJson): #Callback functions under EWrapper
    #     print("Error {} {} {} {}".format(reqId, errorCode, errorString, advancedOrderRejectJson))
    
    # def contractDetails(self, reqId, contractDetails):
    #     print("reqID: {}, contract: {}".format(reqId, contractDetails))
    

def websocket_con():
    app.run() # Run TCP
    # event.wait() #This says that there is an event that is going to happen and I want to wait for it
    # if event.is_set():
    #     app.close()
    
# event = threading.Event() #Create event object
app = TradingApp()
app.connect("127.0.0.1", 7497, clientId=0)

# con_thread = threading.Thread(target=websocket_con) # Use with event 
con_thread = threading.Thread(target=websocket_con, daemon=True) #Initiate websocket on a separate thread so we can close it
con_thread.start()
time.sleep(1)


''' GET CONTRACTS '''
#Creating object of the Contract class - will be used as a parameter for other function calls
def stock(symbol, sec_type="CRYPTO", currency="USD", exchange="PAXOS"):
    contract = Contract() #See contract.py for info. Right click on TWS and go to Financial info
    contract.symbol = symbol #"BTC"#"AAPL"#
    contract.secType = sec_type #"CRYPTO"#"STK"#
    contract.currency = currency #"USD"
    contract.exchange = exchange #"PAXOS"#"ISLAND"#
    return contract

# app.reqContractDetails(100, contract)


''' GET/PRINT HISTORICAL DATA,  '''
#https://interactivebrokers.github.io/tws-api/classIBApi_1_1EClient.html#aad87a15294377608e59aec1d87420594
def histData(req_num, contract, duration, candle_size):
    app.reqHistoricalData(reqId=req_num,
                        contract=contract,
                        endDateTime='',
                        durationStr=duration,
                        barSizeSetting=candle_size,
                        whatToShow='ADJUSTED_LAST',
                        useRTH=1,
                        formatDate=1,
                        keepUpToDate=0,
                        chartOptions=[])

# for ticker in tickers:
#     histData(tickers.index(ticker), stock(ticker), '1 D', '5 mins')
    # time.sleep(5)


''' STORE HISTORICAL DATA IN A DATAFRAME'''
def dataDataframe(tradeapp_obj, tickers):
    df_dict = {}
    for ticker in tickers:
        df_dict[ticker] = pd.DataFrame(tradeapp_obj.data[tickers.index(ticker)])
        df_dict[ticker].set_index("Date", inplace=True)
    return df_dict

# historicalData = dataDataframe(app, tickers)


tickers = ["BTC", "ETH"]
starttime = time.time()
timeout = starttime + 60*5
while time.time() <= timeout:
    for ticker in tickers:
        histData(tickers.index(ticker), stock(ticker), '1 D', '5 mins')
        time.sleep(5)
    time.sleep


# time.sleep(15)
# event.set() #Flag the event to TRUE

data_dict = app.data #Extract data attribute which was hidden in class

'''
NOTES:
    1. Function always has a relevant EClient function within it such as reqMktData
    2. EWrapper functions are defined in the TradingApp class, Eclient functions are called below
    3. Everytime you call EClient functions, put a time.sleep() due to initiation lag. But only have to do it once
'''

#%% Order Management


