'''
Generate 52-week highs

TODO: 
    - Find other metrics and derived metrics like: 1) Acquirer's multiple 2) PE/PB historical range
    - Check on how it refers to lookback period
    - Filter by turnover
    - Compare whether description from MW or TV faster
'''

import os, sys
import time
import pandas as pd
import yfinance as yf
import datetime as dt
from datetime import timedelta
from openpyxl import load_workbook, Workbook

#TODO: Use more dynamic one
os.chdir('C:\\Users\\' + os.getlogin() + '\\Desktop\\Python\\High_Screen') # *** CHANGE DIR AS NECESSARY ***
from admin.get_price_charts import get_price_chart
from admin.get_earnings import get_earnings_TV, gen_earnings_chart
from admin.get_financials import get_financials
from admin.get_other_info import get_descrip_TV
from admin.mail import mail_full, mail_w_earnings #,mail_error

# from admin.get_other_info import get_descrip


# Function to retrieve 52-week list for today and remove unwanted tickers
def get_stocks(today_date, market, suffix):
    try:
        # Retrieve csv of extracted tickers from TradingView Screener
        df = pd.read_csv(f'daily_csv/{today_date}_{market}-52wk-high.csv') # *** CHANGE COUNTRY AS NECESSARY ***
        
        # Remove unwanted symbols
        unwanted_tickers = []
        df = df[~df['Symbol'].isin(unwanted_tickers)]
        
    except FileNotFoundError:
        print(f"52-wk high csv for {today_date} not found")
        sys.exit()
    
    stock_dict = {list(df.Symbol)[i]: list(df.Name)[i] for i in range(len(list(df.Symbol)))}
    
    # Manipulate into yFinance tickers
    if suffix == '.HK':
        stock_dict = {"{:04d}".format(key): value for key, value in stock_dict.items()}
        
    stock_dict = {str(key) + suffix: value for key, value in stock_dict.items()} # Add yahoo suffix to keys

    return stock_dict


# Function to filter out viable stocks from raw list according to certain criteria
def filter_stocks(ticker, market):
    # Download 28 days (depending on start_date variable) of OHLC data
    data = yf.download(tickers=ticker, start=start_date, progress=False)      

    # Error handling for stocks with no data
    if data.shape[0] == 0:
        del_tickers.append(stock)
        del stock_dict[stock]
        print(f"**DELETED** {stock}")
        return
    
    # Check if last entry is today
    try:
        last_date = pd.to_datetime(data.index[-1]).strftime("%Y-%m-%d")    
        if last_date != today_date:
            del_tickers.append(stock)
            del stock_dict[stock]
            print(f"**DELETED** {stock} as last day is not today")
            return                
    except:
        del_tickers.append(stock)
        del stock_dict[stock] #Delete from stock_dict
        print(f"**DELETED** {stock} as yfin has no data")
        return 
    
    ## Filter out Exceptions
    price = data.loc[today_date]["Close"]
    volume = data.loc[today_date]["Volume"]
    avg_volume = data["Volume"].mean()
    data["pct_chg"] = data["Close"].pct_change()
    pct_chg = data.loc[today_date]["pct_chg"] 
    data["turnover"] = data["Adj Close"] * data["Volume"]
    avg_turnover = data["turnover"].mean()
    
    # Below 1 HKD with volume < 3M, Mkt cap > X
    if market == 'Hong Kong':
        if price < 0.1 or volume < 1000000 or pct_chg < -0.15:
            del_tickers.append(stock)
            del stock_dict[stock]
            print(f"**DELETED** {stock} as it does not meet criteria")
            return
        else:
            tickers.append(ticker)
            return
    
    # TODO: Remove AFA/CAZ/CLA/CUS/GNM/GRX/HAW/HNG/RON/FZR
    elif market == 'Australia':
        if price < 0.03:
            del_tickers.append(stock)
            del stock_dict[stock]
            print(f"**DELETED** {stock} as price < A$0.02")
            return
        elif avg_turnover < 100000:
            del_tickers.append(stock)
            del stock_dict[stock]
            print(f"**DELETED** {stock} as average turnover < A$100,000")
            return
        else:
            tickers.append(ticker)
            return
    
    elif market == 'Japan':
        if avg_turnover < 20000000: # 15M JPY = 100k USD
            del_tickers.append(stock)
            del stock_dict[stock]
            print(f"**DELETED** {stock} as average turnover < Y$15M")
            return
        # elif avg_volume < 500000:
        #     del_tickers.append(stock)
        #     del stock_dict[stock]
        #     print(f"**DELETED** {stock} as average volume < 500K")
        #     return
        else:
            tickers.append(ticker)
            return
    
    elif market == 'USA':
        tickers.append(ticker)
    
    # If data is fine, add to final list of tickers and names
    if ticker not in tickers:
        tickers.append(ticker)
    
        
# Function to check for and highlight new tickers not found within the lookback period and modify the email_body variable       
def gen_email_body(market, stock_dict):
    email_body = "" 
    # Extract old tickers
    old_tickers = []
    for i in range(1, lookback):
        dates = (dt.datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
        try:
            with open(f'daily_csv/{dates}_{market}-52wk-high.csv', 'r') as fp: # *** CHANGE COUNTRY AS NECESSARY ***
                s = fp.read()
        except:
            continue

        for ticker in stock_dict:
            if ticker in s and ticker not in old_tickers:
                old_tickers.append(ticker)

    new_tickers = [x for x in stock_dict if x not in old_tickers]
    new_tickers_details = [ticker + ' - ' + stock_dict[ticker] for ticker in new_tickers]
    new_tickers_email = '<span style="background-color: #FFFF00">' + "<br>".join(new_tickers_details) + "</span>" + "<br>"

    old_tickers_details = [ticker + ' - ' + stock_dict[ticker] for ticker in old_tickers]
    email_body = email_body + new_tickers_email + "<br>".join(old_tickers_details) + "<br><br>"
    
    return email_body


# Function to flatten dictionary values
def flatten_dict(d, parent_key='', sep='_'):
    items = []
    for k, v in d.items():
        new_key = parent_key + sep + k if parent_key else k
        if isinstance(v, dict):
            items.extend(flatten_dict(v, new_key, sep=sep).items())
        else:
            items.append((new_key, v))
    return dict(items)

# Function to flatten the dictionary values in the dataframe and convert them to string
def flatten_df(df):
    flattened_df = df.apply(lambda x: flatten_dict(x) if isinstance(x, dict) else x).astype(str)
    flattened_df.reset_index(inplace=True)
    flattened_df.rename(columns={'index': 'Stocks'}, inplace=True)
    flattened_df.insert(1, 'DoB', today_date) # Add DoB
    return flattened_df

## Function to save compiled stocks with financial metrics
# TODO: Add name to compiled excel
def compile_excel(market, df):
    flattened_df = flatten_df(df)
    try:
        workbook = load_workbook(f'compiled_screens/{market}_compiled.xlsx')
    except:
        workbook = Workbook()
        
    if 'Compiled' not in workbook.sheetnames:
        workbook.create_sheet('Compiled')
    
    sheet = workbook['Compiled']

    # Add data to new worksheet in workbook
    sheet.append(list(flattened_df.columns))  # Blank cell for index column
    for row in flattened_df.values:
        sheet.append(list(row))
        
    workbook.save(f'compiled_screens/{market}_compiled.xlsx')

    ## Remove duplicates
    df = pd.read_excel(f'compiled_screens/{market}_compiled.xlsx', sheet_name='Compiled')
    
    # Remove duplicates from the bottom of the DataFrame
    df = df.drop_duplicates(subset=df.columns[0], keep='first')
    
    # Drop redundant headers
    df = df[df['Stocks'] != 'Stocks']
    
    # Save the updated DataFrame back to the Excel file
    df.to_excel(f'compiled_screens/{market}_compiled.xlsx', sheet_name='Compiled', index=False)


# screener_name -> From Tradingview url / suffix -> YahooFin suffix / TV_suffix -> https://www.tradingview.com/symbols/NASDAQ-AAL/
if __name__ == "__main__":
    start_time_full = time.perf_counter()

    # markets = {'Hong Kong': {'screener_name': 'hong-kong', 'suffix':'.HK', 'TV_suffix': 'HKEX'},
    #             'Australia': {'screener_name': 'australia', 'suffix':'.AX', 'TV_suffix': 'ASX'},
    #                 'Japan': {'screener_name': 'japan', 'suffix':'.T', 'TV_suffix': 'TSE'}
    #           }
    
    # markets = {'Japan': {'screener_name': 'japan', 'suffix':'.T', 'TV_suffix': 'TSE'}}
    # markets = {'Australia': {'screener_name': 'australia', 'suffix':'.AX', 'TV_suffix': 'ASX'}}
    # markets = {'Hong Kong': {'screener_name': 'hong-kong', 'suffix':'.HK', 'TV_suffix': 'HKEX'}}
    markets = {'USA': {'screener_name': 'usa', 'suffix':'', 'TV_suffix': ''}}


    for market in markets:
        print(f"====== Processing 52-Week Highs for {market} =======")
        start_time = time.perf_counter()
        
        ''' Define global variables '''
        tickers = []
        del_tickers = []
        descriptions = []
        
        # Change date to one day ago for US scrape because scrape will be the next day local time
        if market == 'USA':
            today_date = (dt.datetime.now() - dt.timedelta(days=1)).strftime("%Y-%m-%d")
        else:
            today_date = dt.datetime.now().strftime("%Y-%m-%d")       
        # today_date = '2023-09-12' # For debugging purposes
        
        start_date = (dt.datetime.now() - timedelta(days=28)).strftime("%Y-%m-%d")
        lookback = 7 # Used as lookback period to find new tickers within the past x no. of days
    
        # Define email variables
        email_date = dt.datetime.now().strftime("%d %b")
        email_mailTo = 'ervin.lzh@gmail.com'
        email_subject = f'[52W Highs - {market}] - {email_date}'
        
        financials_batch_size = 20 # For Generate financials function below
        email_batch_size = 20 # For email function below

        ''' Execute functions'''
        # Get list of stocks 
        stock_dict = get_stocks(today_date, markets[market]['screener_name'], markets[market]['suffix'])
        
        # Filter list of stocks 
        for stock in stock_dict.copy():
            filter_stocks(stock, market)
                
        print(f"Today's 52-wk high tickers for {market}: {tickers}\n")
        if del_tickers:
            print(f"These tickers were deleted: {del_tickers}")

        if stock_dict:
            for stock in stock_dict:
                try:
                    # Generate price charts
                    get_price_chart(stock, stock_dict[stock])
                except:
                    continue
            
            #TODO: Get descriptions asynchronously
            ''' Get dataframe of stock descriptions'''
            for stock in stock_dict:
                symbol = stock.split('.')[0]
                
                # Remove leading 0s for hong kong stocks
                if market == 'Hong Kong':
                    symbol = symbol.lstrip('0')
                    
                try:
                    # description = get_descrip(symbol, market)
                    description = get_descrip_TV(symbol, markets[market]['TV_suffix'])
                    descriptions.append(description)
                except Exception as e:
                    print(str(e))
                    descriptions.append('-')
            
            descrip_df = pd.DataFrame({'Description': descriptions}, index=tickers)
            
            
            '''Generate earnings charts'''
            earnings_data = get_earnings_TV(stock_dict) # Returns a dictionary of earnings trend
            gen_earnings_chart(earnings_data, stock_dict)
                        
            #TODO: If there's error for a certain name, whole batch will have no data. Fix it by isolating ticker and removing
            # '''Generate financials'''
            # financials_df = pd.DataFrame()
            # financials_batches = [tickers[i:i+financials_batch_size] for i in range(0, len(tickers), financials_batch_size)] # Split tickers into batches of 20
            # for batch in financials_batches:
            #     try:
            #         df = get_financials(batch)
            #         financials_df = pd.concat([financials_df, df], axis=0, sort=False)
            #     except Exception as e:
            #         error = str(e)
            #         print(error)
            #         # Handle if error is 'Server replied with HTTP 404 code while opening the url: https://query2.finance.yahoo.com/v10/finance/quoteSummary/2954.hk?modules=financialData&formatted=False&lang=en-US&region=US&corsDomain=finance.yahoo.com'
            #         try:
            #             index_start = error.rfind('/') + 1
            #             index_end = error.find('?')
            #             if index_start != -1 and index_end != -1:  # Check if both indexes are valid
            #                 isolated_ticker = error[index_start:index_end]
            #                 if isolated_ticker.upper() in batch:
            #                     batch.remove(isolated_ticker.upper())
            #                     df = get_financials(batch)
            #                     financials_df = pd.concat([financials_df, df], axis=0, sort=False)
            #         except Exception as e:
            #             print(str(e))
            
            # # Combine financials df with other df to get full df
            # financials = pd.concat([financials_df, descrip_df], axis=1, sort=False)
            financials = descrip_df
            
            ## Get email body and send email
            # Split email up if too many stocks
            if len(stock_dict) > email_batch_size:
                email_batches = [dict(list(stock_dict.items())[i:i+email_batch_size]) for i in range(0, len(stock_dict), email_batch_size)]
            else:
                email_batches = [stock_dict]
            
            for batch_dict in email_batches:
                # Execute email functions
                email_body = gen_email_body(markets[market]['screener_name'], batch_dict)
                
                # Send mail
                # mail_full(batch_dict, email_mailTo, email_subject, email_body, financials)
                mail_w_earnings(batch_dict, email_mailTo, email_subject, email_body, financials, markets[market]['TV_suffix'])
                
        '''Save compiled workbook'''
        # excel_market = markets[market]['TV_suffix']
        # try:
        #     compile_excel(excel_market, financials_df)
        # except Exception as e:
        #     print(f"Could not compile excel for {market} due to: {str(e)}")
        
        # else:
        #     print("There are NO 52-week high stocks today")
    
        end_time = time.perf_counter()
        print(f"Total time elapsed for 52-Week Highs Screen - {market}: {end_time - start_time:.2f} seconds")
        print(f"====== 52-Week Highs Screen for {market} Completed =======")
    
    end_time_full = time.perf_counter()
    print(f"\nTotal time elapsed for entire 52-Week Highs Screen: {end_time - start_time:.2f} seconds")
    print("====== 52-Week Highs Screen Completed =======")

#%%
# import time
# import pandas as pd
# from yahoofinancials import YahooFinancials

# tickers = [str(key) + '.T' for key in stock_dict.keys()]
# tickers = tickers[:50]

# df1 = pd.read_csv(f'daily_csv/2023-06-11_australia-52wk-high.csv')
# tickers1 = [ticker + '.AX' for ticker in df1.Symbol]
# df2 = pd.read_csv(f'daily_csv/2023-06-11_hong-kong-52wk-high.csv')
# tickers2 = ["{:04d}".format(ticker) + '.HK' for ticker in df2.Symbol]
# df3 = pd.read_csv(f'daily_csv/2023-06-11_thailand-52wk-high.csv')
# tickers3 = [ticker + '.BK' for ticker in df3.Symbol]
# df4 = pd.read_csv(f'daily_csv/2023-06-11_singapore-52wk-high.csv')
# tickers3 = [ticker + '.SI' for ticker in df4.Symbol]
# tickers = tickers1 + tickers2 + tickers3


# start_time = time.perf_counter()
# # summary = YahooFinancials(tickers, concurrent=True).get_summary_data()
# summary = YahooFinancials(tickers, concurrent=True, max_workers=100).get_summary_data()
# # financial_data = YahooFinancials(tickers, concurrent=True, max_workers=50).get_financial_data()
# # key_statistics = YahooFinancials(tickers, concurrent=True, max_workers=50).get_key_statistics_data()
# end_time = time.perf_counter()
# print(f"Total time elapsed for process: {end_time - start_time:.2f} seconds")

# test = YahooFinancials(tickers, concurrent=True, max_workers=100).get_historical_price_data('2023-01-01', '2023-06-12', 'daily')


#%% EXTRA CODE

## Suppress YFINANCE messages

# import warnings
# import yfinance as yf

# def suppress_warning(message, category, filename, lineno, file=None, line=None):
#     if "No timezone found, symbol may be delisted" in str(message):
#         return
#     else:
#         return warnings.defaultaction(message, category, filename, lineno, file=None, line=None)

# # Suppress the specific warning
# warnings.showwarning = suppress_warning

# # Rest of your code
# data = yf.download("281310.KQ", start="2023-01-01", end="2023-05-31")
# Continue processing the downloaded data


 #Change HK stock_dict back to str
        # if market == 'HK':
        #     stock_dict = {"{:04d}".format(key): value for key, value in stock_dict.items()}
