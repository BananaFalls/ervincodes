# -*- coding: utf-8 -*-
"""
IBAPI - Implementing scanner to find top gap up stocks

@author: Mayank Rasu (http://rasuquant.com)
"""

from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.scanner import ScannerSubscription, ScanData
from ibapi.tag_value import *
import time
import threading
import os


class TradeApp(EWrapper, EClient):
    def __init__(self):
        EClient.__init__(self, self) 
    
    def scannerData(self, reqId, rank, contractDetails, distance, benchmark, projection, legsStr):
        super().scannerData(reqId, rank, contractDetails, distance, benchmark, projection, legsStr)
        print("ScannerData. ReqId:", reqId, ScanData(contractDetails.contract, rank, distance, benchmark, projection, legsStr))
        tickers.append(contractDetails.contract.symbol) # Store symbols in tickers global variable list

def usStkScan(asset_type="STK",asset_loc="STK.NASDAQ",scan_code="HIGH_OPEN_GAP", scan_options = [], filter_options = []): 
    # Change the parameters to scan for other things according to scanner_params.xml
    # scan_code: Ctr F in scanner_params.xml document for a keyword for the scan you want to do and find scan code under <ScanType><scanCode>
    scan_obj = ScannerSubscription()
    scan_obj.numberOfRows = 10 # Max 50 results per scan
    scan_obj.instrument = asset_type
    scan_obj.locationCode = asset_loc
    scan_obj.scanCode = scan_code
    scan_obj.
    
    scan_options = scan_options
    filter_options = filter_options
    return scan_obj

def websocket_con():
    app.run()
    
app = TradeApp()
app.connect(host='127.0.0.1', port=7497, clientId=23) #port 4002 for ib gateway paper trading/7497 for TWS paper trading

con_thread = threading.Thread(target=websocket_con, daemon=True)
con_thread.start()
time.sleep(1) # some latency added to ensure that the connection is established


""" Scanning options """
# Pure scan_code scan without filters
tickers = []
app.reqScannerSubscription(20,usStkScan(), [], [])
time.sleep(2)
print(tickers)

# Scan with scan/ filter options
tickers = []
scan_options = []
filter_options = [
    TagValue("volumeAbove", "1000000"),
    TagValue("priceAbove", "1")
    ]

app.reqScannerSubscription(21,usStkScan(), scan_options, filter_options)
time.sleep(2)
print(tickers)

# Scan with different scan_code
tickers = []

app.reqScannerSubscription(22,usStkScan(scan_code="HIGH_VS_52W_HL"), [], [])

# Close the subscription since it is actually a streaming scanner meaning it is dynamically updated
app.cancelScannerSubscription(20) # Use the same reqId as above, which is 20 in this case 
print(tickers)

