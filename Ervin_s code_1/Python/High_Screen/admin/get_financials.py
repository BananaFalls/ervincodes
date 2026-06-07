'''
Generate financial stats for a list of stocks

TODO:
    - Add timeout function/ proxies to get_ functions such that code does not get stuck
'''

import math
import time
import pandas as pd
from urllib import request, parse
from bs4 import BeautifulSoup
from yahoofinancials import YahooFinancials


def create_suffix(n):
    suffix = ['', 'K', 'M', 'B', 'T']
    n = float(n)
    suffixID = max(0,min(len(suffix)-1,
                        int(math.floor(0 if n == 0 else math.log10(abs(n))/3))))

    return '{:.2f} {}'.format(n / 10**(3 * suffixID), suffix[suffixID])


def create_pct(n):
    if n != None:
        return '{:.1%}'.format(n)
    else:
        return '-'


def create_ratio(n):
    if n != None:
        n = str(round(n ,1)) + 'x'
        return n
    else:
        return '-'


def create_curr_str(n):
    if n != None:
        n = str(n)
        return n
    else:
        return '-'

# Extract financials from YahooFinancials
def extract_info(tickers):
    summary = YahooFinancials(tickers, concurrent=True, max_workers=70).get_summary_data()
    financial_data = YahooFinancials(tickers, concurrent=True, max_workers=70).get_financial_data()
    key_statistics = YahooFinancials(tickers, concurrent=True, max_workers=70).get_key_statistics_data()
    stock_profile = YahooFinancials(tickers, concurrent=True, max_workers=70).get_stock_profile_data()
    # earnings = YahooFinancials(tickers, concurrent=True, max_workers=70).get_stock_earnings_data()
    
    # Create a list of the extracted dictionaries 
    dict_list = [summary, financial_data, key_statistics, stock_profile]

    return dict_list

# Format output variables
def format_variables(dict_list, tickers):
    suffixes = ['marketCap', 'volume', 'averageDailyVolume10Day', 'totalCash', 'totalDebt']
    percentages = ['heldPercentInsiders', 'trailingAnnualDividendYield', 'dividendYield', 'payoutRatio', 'returnOnAssets', 'returnOnEquity']
    ratios = ['trailingPE', 'forwardPE', 'pegRatio', 'priceToBook', 'enterpriseToEbitda']
    currencies = ['trailingAnnualDividendRate', 'trailingEps', 'forwardEps', 'dividendRate']
    
    for dictionary in dict_list:
        for ticker in tickers:
            # Change format for suffixes
            for key in suffixes:
                if key in dictionary[ticker]:
                    try:
                        dictionary[ticker][key] = create_suffix(dictionary[ticker][key])
                    except Exception as e:
                        print(f"{ticker}/{key}: {e}")
                        continue
            # Change format for percentages
            for key in percentages:
                if key in dictionary[ticker]:
                    try:
                        dictionary[ticker][key] = create_pct(dictionary[ticker][key])
                    except Exception as e:
                        print(f"{ticker}/{key}/{dictionary[ticker][key]}: {e}")
                        continue
            # Change format for ratios
            for key in ratios:
                if key in dictionary[ticker]:
                    try:
                        dictionary[ticker][key] = create_ratio(dictionary[ticker][key])
                    except Exception as e:
                        print(f"{ticker}/{key}/{dictionary[ticker][key]}: {e}")
                        continue
            # Change format to get str + currency
            for key in currencies:
                if key in dictionary[ticker]:
                    try:
                        dictionary[ticker][key] = create_curr_str(dictionary[ticker][key])
                    except Exception as e:
                        print(f"{ticker}/{key}/{dictionary[ticker][key]}: {e}")
                        continue
    
    return dict_list
                

def get_financials(tickers):
    print("\n====== Processing financials for tickers =======")
    start_time = time.perf_counter()

    dict_list = extract_info(tickers)
    dict_list = format_variables(dict_list, tickers)
    
    df_final = pd.DataFrame()
    for dictionary in dict_list:
        df = pd.DataFrame()
        # Create a df with stocks as rows and all variables as columns, '-' for NA values
        for ticker, values in dictionary.items():
            values_list = [values]
            temp_df = pd.DataFrame(values_list, index=[ticker])
            df = pd.concat([df, temp_df], axis=0, sort=False)
            
        df.fillna('-', inplace=True)         # Fill missing values with '-'
        df_final = pd.concat([df_final, df], axis=1, sort=False)         # Combine dataframes

    df_final = df_final.loc[:, ~df_final.columns.duplicated()]
    
    end_time = time.perf_counter()
    print(f"Total time elapsed to get financials: {end_time - start_time:.2f} seconds")
    return df_final

def get_financials_TV(symbol, market):
    if market == '':
        url = f'https://www.tradingview.com/symbols/{symbol}/'
    else:
        url = f'https://www.tradingview.com/symbols/{market}-{symbol}/'
    response = request.urlopen(url)
    html = BeautifulSoup(response, 'html.parser')
    element = html.find('div', text='Market capitalization')
    # mkt_cap = html.select('div[text*=Market capitalization]')
    if element:
        # Navigate to the element below it (assuming it's a sibling)
        next_element = element.find_next()

        if next_element:
            print("Element below 'Market capitalization':", next_element.get_text())
            print(str(next_element))
        else:
            print("No element found below 'Market capitalization'.")

    descrip_elements = html.select('p[class*=content]')
    description = descrip_elements[0].text if descrip_elements else '-'

    return description


#%% FOR YFINANCE EARINNGS DATE


# import datetime

# timestamp = 1691121600
# date = datetime.datetime.fromtimestamp(timestamp)
# human_readable_date = date.strftime('%Y-%m-%d %H:%M:%S')

# print(human_readable_date)


#%%

# import math
# import win32com.client as win32  
# import pandas as pd
# from yahoofinancials import YahooFinancials
# ticker = 'PTT.BK'
# key_statistics = YahooFinancials(ticker, concurrent=True).get_key_statistics_data()


#%%

# print(YahooFinancials('SMT.BK').get_financial_stmts('quarterly', 'income')
# print(YahooFinancials('SMT.BK').get_market_cap())
# print(YahooFinancials('SMT.BK').get_stock_earnings_data())
# print(financial_data)
# summary[ticker]['marketCap'])

# pct = "{:.1%}".format(financial_data['MTC.BK']['returnOnEquity'])
# suffix = create_suffix(financial_data['MTC.BK']['totalCash'])
# div = str(summary['MTC.BK']['trailingAnnualDividendRate']) + ' THB' #
# ratio = str(round(key_statistics['MTC.BK']['priceToBook'] ,1)) + 'x'

# tickers = ['PTT.BK', 'SAWAD.BK', 'MTC.BK', 'PLUS.BK', 'U96.SI', 'C6L.SI']
# summary = YahooFinancials(tickers, concurrent=True).get_summary_data()
# print(YahooFinancials('1958.HK').get_summary_data()['1958.HK']['currency'])
# print(summary['MTC.BK']['trailingAnnualDividendRate'])
# marketCap
# currency
# volume
# averageDailyVolume10Day
# print(YahooFinancials('SMT.BK').get_three_month_avg_daily_volume())

# trailingAnnualDividendRate
# trailingAnnualDividendYield
# dividendRate
# dividendYield
# payoutRatio

# trailingPE
# forwardPE

# ########
# financial_data = YahooFinancials(tickers, concurrent=True).get_financial_data()
# print(YahooFinancials('1958.HK').get_financial_data()['1958.HK']['totalCash'])
# returnOnAssets
# returnOnEquity
# financialCurrency
# totalCash
# totalDebt

# ######
# key_statistics = YahooFinancials(tickers, concurrent=True).get_key_statistics_data()
# print(YahooFinancials('SAWAD.BK').get_key_statistics_data()['SAWAD.BK']['enterpriseToEbitda'])
# priceToBook
# pegRatio
# trailingEps
# forwardEps
# enterpriseToEbitda
# heldPercentInsiders

# totalAssets
# exDividendDate
# volumeAllCurrencies
# averageVolume
# priceToSalesTrailing12Months
# fiveYearAvgDividendYield
# fiftyTwoWeekHigh
# fiftyTwoWeekLow