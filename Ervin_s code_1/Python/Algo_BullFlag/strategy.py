# -*- coding: utf-8 -*-
"""
Created on Sun Sep  3 16:11:33 2023

@author: ervin
"""

'''
Strategy logistics:
1. Scanning parameters (TV/ Finviz/ TWS scanner)
    - New 6M break
    - Close price within x% of day high
    - Above x notional traded 
    
1a. Potential scanning parameters
    - Day change % < x% (To too huge of a gainer that reduces edge for follow through)

2. Store these guys in a csv file with date of entry

3. Filtering & Management of data
    - Before market, download price data from entry date to current date (Can use TWS or yFin)
    - Check if T+1 candles and after are within x% range of T candle's high
    - Get list of those that have at least T+3 setup
    - Delete names that go out of the band/ conso for too long

4. Buy criteria
    - Stocks that open within the range and break of range high
    - Gap above range high but within x%

'''

