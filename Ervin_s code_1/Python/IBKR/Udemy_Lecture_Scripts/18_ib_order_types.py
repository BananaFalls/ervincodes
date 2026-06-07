# -*- coding: utf-8 -*-
"""
IBAPI - IB Order Types

@author: Mayank Rasu (http://rasuquant.com/wp/)
"""


from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract
from ibapi.order import Order
import threading
import time


class TradingApp(EWrapper, EClient):
    def __init__(self):
        EClient.__init__(self,self)
        
    def error(self, reqId, errorCode, errorString, test):
        print("Error {} {} {}".format(reqId,errorCode,errorString))
        
    def nextValidId(self, orderId):
        super().nextValidId(orderId)
        self.nextValidOrderId = orderId
        print("NextValidId:", orderId)

def websocket_con():
    app.run()
    
app = TradingApp()      
app.connect("127.0.0.1", 7497, clientId=1)

# starting a separate daemon thread to execute the websocket connection
con_thread = threading.Thread(target=websocket_con, daemon=True)
con_thread.start()
time.sleep(1) # some latency added to ensure that the connection is established

# creating object of the Contract class - will be used as a parameter for other function calls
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

#creating object of the limit order class - will be used as a parameter for other function calls
def limitOrder(direction,quantity,lmt_price):
    order = Order()
    order.action = direction
    order.orderType = "LMT"
    order.totalQuantity = quantity
    order.lmtPrice = lmt_price
    return order

def marketOrder(direction,quantity):
    order = Order()
    order.action = direction
    order.orderType = "MKT"
    order.totalQuantity = quantity
    return order

def marketOrderCrypto(direction,quantity, cashQty): #CashQty required for crypto orders
    order = Order()
    order.action = direction
    order.orderType = "MKT"
    order.totalQuantity = quantity
    order.tif = "IOC"
    order.cashQty = cashQty
    return order

def stopOrder(direction,quantity,st_price):
    order = Order()
    order.action = direction
    order.orderType = "STP"
    order.totalQuantity = quantity
    order.auxPrice = st_price
    return order

def trailStopOrder(direction,quantity,st_price,tr_step=1):
    order = Order()
    order.action = direction
    order.orderType = "TRAIL"
    order.totalQuantity = quantity
    order.auxPrice = tr_step
    order.trailStopPrice = st_price
    return order


order_id = app.nextValidOrderId
app.placeOrder(order_id,crypto("ETH"),marketOrderCrypto("BUY",1, "100000000"))
time.sleep(5)

order_id = app.nextValidOrderId
app.placeOrder(order_id,usTechStk("Meta"),marketOrder("BUY",100))
time.sleep(5)

app.reqIds(-1)
time.sleep(2)
order_id = app.nextValidOrderId
app.placeOrder(order_id,usTechStk("META"),stopOrder("SELL",1,200))
time.sleep(5)

app.reqIds(-1)
time.sleep(2)
order_id = app.nextValidOrderId
app.placeOrder(order_id,usTechStk("TSLA"),trailStopOrder("BUY",1,1400,2)) # EClient function to request contract details
time.sleep(5) # some latency added to ensure that the contract details request has been processed

