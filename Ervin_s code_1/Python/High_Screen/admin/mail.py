'''
Email helper functions
TODO:
    - Insert link to Tradingview dashboard (https://www.tradingview.com/symbols/NASDAQ-NVDA/financials-overview/)
    - Add acquirer's multiple and other useful derived metrics
'''
import os
import win32com.client as win32  
import base64
import math

def mail(stocks, mail_to, subject, body):   
    mail = win32.Dispatch('outlook.application').CreateItem(0)
    mail.To = mail_to
    mail.Subject = subject    
    mail.HTMLBody = body 

    total_stocks = len(stocks)
    count = 0
    for ticker in stocks:
        count += 1
        try:
            data = open(f'charts/{ticker}.png', 'rb').read() # read bytes from file
            data_base64 = base64.b64encode(data)  # encode to base64 (bytes)
            data_base64 = data_base64.decode()    # convert bytes to string
            html = '<img src="data:image/jpeg;base64,' + data_base64 + '">' # embed in html     
            
            mail.HTMLBody =  mail.HTMLBody + '<h5>' + ticker + '</h5><br>' + html + ("<br><hr/><br>")
            print(f'Price chart attached for {ticker} --> {total_stocks - count} stocks left')

        except Exception as e:
            mail.HTMLBody =  mail.HTMLBody + (f"<b>------------ {ticker}: NO Chart Attached ------------</b><br>") + ("<br><hr/><br>")
            print(f"Price chart not attached for {ticker} due to {e} --> {total_stocks - count} stocks left")
            
            continue
        
    mail.Display(False)
    mail.Send()
    print("Email sent!")


def mail_w_earnings(ticker_dict, mail_to, subject, body, financials, suffix):
    print("\n====== Processing Email =======")
    mail = win32.Dispatch('outlook.application').CreateItem(0)
    mail.To = mail_to
    mail.Subject = subject    
    mail.HTMLBody = body 

    total_stocks = len(ticker_dict)
    count = 0
    
    if suffix == 'HKEX':
        ticker_dict = {key.lstrip('0'): value for key, value in ticker_dict.items()}
        
    for ticker in ticker_dict: 
        symbol = ticker.split('.')[0]
        if suffix == '':
            url = f'https://www.tradingview.com/symbols/{symbol}/financials-overview/'
        else: 
            url = f'https://www.tradingview.com/symbols/{suffix}-{symbol}/financials-overview/'
        count += 1
        
        # Define other variables
        description = assign_value(financials, ticker, 'Description') 
        
        try:
            data = open(f'price_charts/{ticker}.png', 'rb').read() # read bytes from file
            data_base64 = base64.b64encode(data)  # encode to base64 (bytes)
            data_base64 = data_base64.decode()    # convert bytes to string
            html = '<img src="data:image/jpeg;base64,' + data_base64 + '">' # embed in html     
            
            mail.HTMLBody =  mail.HTMLBody + '<h5>' + symbol + '</h5><br>' + html + '<br>'
            print(f'\nPrice chart attached for {ticker} --> {total_stocks - count} stocks left')

            if os.path.exists(f'earnings/charts/{ticker}_fin.png'):
                data = open(f'earnings/charts/{ticker}_fin.png', 'rb').read() # read bytes from file
                data_base64 = base64.b64encode(data)  # encode to base64 (bytes)
                data_base64 = data_base64.decode()    # convert bytes to string
                html = '<img src="data:image/jpeg;base64,' + data_base64 + '">' # embed in html     
                
                mail.HTMLBody =  mail.HTMLBody + html + ("<br><hr/><br>")
                print(f'Earnings chart attached for {ticker}')

            else:
                mail.HTMLBody =  mail.HTMLBody + (f"<b>------------ {ticker}: No Earnings Chart ------------</b><br>") + ("<br><hr/><br>")
                print(f'Earnings chart NOT attached for {ticker}')

                pass
            
            ## Insert description
            mail.HTMLBody =  mail.HTMLBody + '<h4>Description:</h4>' + description + ("<br><br>")
            
            ## Insert link to TradingView financials overview page
            mail.HTMLBody =  mail.HTMLBody + 'Financials: ' + url + ("<br><br>")


        except Exception as e:
            mail.HTMLBody =  mail.HTMLBody + (f"<b>------------ {ticker}: No Price Chart ------------</b><br>")
            print(f"Data NOT attached for {ticker} due to {e} --> {total_stocks - count} stocks left")
            
            continue
      
    mail.Display(False)
    mail.Send()
    print('\n')
    print("\nEmail sent!")

# Helper function for mail_full
def assign_value(data, ticker, variable, default='-'):
    try:
        value = data.loc[ticker, variable] 
    except KeyError:
        value = default
    return value

def mail_full(ticker_dict, mail_to, subject, body, financials):
    print("\n====== Processing Email =======")
    mail = win32.Dispatch('outlook.application').CreateItem(0)
    mail.To = mail_to
    mail.Subject = subject    
    mail.HTMLBody = body 

    total_stocks = len(ticker_dict)
    count = 0
    for ticker in ticker_dict:
        symbol = ticker.split('.')[0]
        count += 1
        
        # Define variables for financials from dataframe provided as argument        
        market_cap = assign_value(financials, ticker, 'marketCap')
        eps_ttm = assign_value(financials, ticker, 'trailingEps')
        ROA = assign_value(financials, ticker, 'returnOnAssets')
        dividend_rate = assign_value(financials, ticker, 'trailingAnnualDividendRate')
        insider_percent = assign_value(financials, ticker, 'heldPercentInsiders')
        eps_fwd = assign_value(financials, ticker, 'forwardEps')
        ROE = assign_value(financials, ticker, 'returnOnEquity')
        div_yield_ttm = assign_value(financials, ticker, 'trailingAnnualDividendYield')
        volume = assign_value(financials, ticker, 'volume')
        PE_ttm = assign_value(financials, ticker, 'trailingPE')
        cash = assign_value(financials, ticker, 'totalCash')
        div_fy = assign_value(financials, ticker, 'dividendRate')
        avg_volume_10d = assign_value(financials, ticker, 'averageDailyVolume10Day')
        PE_fwd = assign_value(financials, ticker, 'forwardPE')
        debt = assign_value(financials, ticker, 'totalDebt')
        div_yield_fy = assign_value(financials, ticker, 'dividendYield')
        PEG_ratio = assign_value(financials, ticker, 'pegRatio')
        ev_ebitda = assign_value(financials, ticker, 'enterpriseToEbitda')
        payout_ratio = assign_value(financials, ticker, 'payoutRatio')
        reporting_currency = assign_value(financials, ticker, 'financialCurrency')
        PB = assign_value(financials, ticker, 'priceToBook')
        
        # Define other variables
        sector = assign_value(financials, ticker, 'sector')
        industry = assign_value(financials, ticker, 'industry')
        website = assign_value(financials, ticker, 'website')
        description = assign_value(financials, ticker, 'Description') 
        
        ## Insert price charts - If no price chart, email will not output financials either. Hence try/except is for price chart
        try:
            data = open(f'price_charts/{ticker}.png', 'rb').read() # read bytes from file
            data_base64 = base64.b64encode(data)  # encode to base64 (bytes)
            data_base64 = data_base64.decode()    # convert bytes to string
            html = '<img src="data:image/jpeg;base64,' + data_base64 + '">' # embed in html     
            
            mail.HTMLBody =  mail.HTMLBody + symbol + '<br>' + html
            print(f'\nPrice chart attached for {ticker} --> {total_stocks - count} stocks left')
            
            ## Insert earnings chart
            if os.path.exists(f'earnings/charts/{ticker}_fin.png'):
                data = open(f'earnings/charts/{ticker}_fin.png', 'rb').read() # read bytes from file
                data_base64 = base64.b64encode(data)  # encode to base64 (bytes)
                data_base64 = data_base64.decode()    # convert bytes to string
                html = '<img src="data:image/jpeg;base64,' + data_base64 + '">' # embed in html     
                
                mail.HTMLBody =  mail.HTMLBody + html + ("<hr/>")
                print(f'Earnings chart attached for {ticker}')

            else:
                mail.HTMLBody =  mail.HTMLBody + ("<b>------------ NO Earnings Chart ------------</b><br>") + ("<br><hr/><br>")
                print(f'Earnings chart == NOT == attached for {ticker}')
            
            ## Insert Industry, Sector, Website
            # TODO: Insert link to Tradingview dashboard (https://www.tradingview.com/symbols/NASDAQ-NVDA/financials-overview/)
            mail.HTMLBody =  mail.HTMLBody + '<b>Sector: </b>' + sector + '&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;' + '<b>Industry: </b>' + industry + '&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;' + '<b>Website: </b>' + website + ("<br><br>")
                
            ## Insert description
            mail.HTMLBody =  mail.HTMLBody + '<h4>Description:</h4>' + description + ("<br><br>")
            
            ## Insert financials 
            mail.HTMLBody = mail.HTMLBody + (f'<table style="width:90%; font-size:13px">\
                          <tr>\
                            <th style="text-align:left; font-size:17px"><u>Basic</u></th>\
                            <th style="text-align:left; font-size:17px"><u>Ratios</u></th>\
                            <th style="text-align:left; font-size:17px"><u>Returns</u></th>\
                            <th style="text-align:left; font-size:17px"><u>Dividends</u></th>\
                          </tr>\
                    \
                          <tr>\
                            <td><li><b>Market Cap</b>: {market_cap}</li></td>\
                            <td><li><b>EPS (TTM)</b>: {eps_ttm}</li></td>\
                            <td><li><b>ROA</b>: {ROA}</li></td>\
                            <td><li><b>Div (TTM)</b>: {dividend_rate}</li></td>\
                          </tr>\
                    \
                          <tr>\
                            <td><li><b>Insider %</b>: {insider_percent}</li></td>\
                            <td><li><b>EPS (Fwd)</b>: {eps_fwd}</li></td>\
                            <td><li><b>ROE</b>: {ROE}</li></td>\
                            <td><li><b>Div Yield (TTM)</b>: {div_yield_ttm}</li></td>\
                          </tr>\
                    \
                          <tr>\
                            <td><li><b>Volume</b>: {volume}</li></td>\
                            <td><li><b>PE (TTM)</b>: {PE_ttm}</li></td>\
                            <td><li><b>Cash</b>: {cash}</li></td>\
                            <td><li><b>Div (FY)</b>: {div_fy}</li></td>\
                          </tr>\
                    \
                          <tr>\
                            <td><li><b>Avg Volume (10D)</b>: {avg_volume_10d}</li></td>\
                            <td><li><b>PE (Fwd)</b>: {PE_fwd}</li></td>\
                            <td><li><b>Debt</b>: {debt}</li></td>\
                            <td><li><b>Div Yield (FY)</b>: {div_yield_fy}</li></td>\
                          </tr>\
                    \
                        <tr>\
                          <td><li><b>Avg Volume (3M)</b>: </li></td>\
                          <td><li><b>PEG</b>: {PEG_ratio}</li></td>\
                          <td><li><b>EV/EBITDA</b>: {ev_ebitda}</li></td>\
                          <td><li><b>Payout Ratio</b>: {payout_ratio}</li></td>\
                        </tr>\
                  \
                        <tr>\
                          <td><li><b>Reporting Currency</b>: {reporting_currency}</li></td>\
                          <td><li><b>PB</b>: {PB}</li></td>\
                        </tr>\
                  \
                        </table>') + ("<br><hr/><br>")

        except Exception as e:
            mail.HTMLBody =  mail.HTMLBody + (f"<b>------------ {ticker}: NO Data ------------</b><br>")
            print(f"Data NOT attached for {ticker} due to {e} --> {total_stocks - count} stocks left")
            
            continue
      
    mail.Display(False)
    mail.Send()
    print("Email sent! \n")


def email_error(process, error):   
        
    mail = win32.Dispatch('outlook.application').CreateItem(0)
    mail.To = 'ervin.lzh@gmail.com'
    mail.Subject = '[ERROR] - ' + f'{process}'      
    mail.HTMLBody = f'There has been an error processing {process} due to:\n {error}' 
        
    mail.Display(False)
    mail.Send()
    print("ERROR Email sent!")

#%%

# def create_suffix(n):
#     suffix = ['', 'K', 'M', 'B', 'T']
#     n = float(n)
#     suffixID = max(0,min(len(suffix)-1,
#                         int(math.floor(0 if n == 0 else math.log10(abs(n))/3))))

#     return '{:.2f} {}'.format(n / 10**(3 * suffixID), suffix[suffixID])

# def email_w_fin(stocks, mail_to, subject, body):   
    
#     os.chdir('C:\\Users\\' + os.getlogin() + '\\Desktop\\Python\\ToMail')
    
#     mail = win32.Dispatch('outlook.application').CreateItem(0)
#     mail.To = mail_to
#     mail.Subject = subject    
#     mail.HTMLBody = body 
    
#     for ticker in stocks:
#         stock = yf.Ticker(ticker)
#         print(f"Generating financial metrics for {ticker}")
#         myKeys = ['longBusinessSummary', 'website', 'currency', 'forwardPE', 'sector', 'industry', 'marketCap',
#                   'averageVolume', 'financialCurrency', 'averageDailyVolume10Day', 'trailingPE', 'forwardPE',
#                   'enterpriseToEbitda', 'returnOnEquity', 'returnOnAssets', 'dividendYield', 'payoutRatio',
#                   'grossMargins', 'operatingMargins', 'profitMargins', 'debtToEquity', 'totalCash', 'totalDebt']
#         myValues = []
#         for i in myKeys:
#             try:
#                 result = stock.info[i]
#             except:
#                 result = '-'
#             myValues.append(result)
#         var = dict(zip(myKeys, myValues))

#         for k, v in var.items():
#             if v is None:
#                 var[k] = '-'
                
#         ratios = ['trailingPE', 'forwardPE', 'enterpriseToEbitda']        
#         for x in ratios:
#             try:
#                 if var[x] != '-':
#                     var[x] = str(round(var[x] ,1)) + 'x'
#             except:
#                 var[x] =  '-'
            
#         key_nums = ['averageDailyVolume10Day', 'averageVolume', 'marketCap', 'totalCash', 'totalDebt']
#         for x in key_nums:
#             if var[x] != '-':
#                 var[x] = create_suffix(var[x])
        
#         pct = ['dividendYield', 'grossMargins', 'operatingMargins', 'profitMargins', 'payoutRatio',
#                'returnOnAssets', 'returnOnEquity']
#         for x in pct:
#             if var[x] != '-':
#                 var[x] = "{:.1%}".format(var[x]) #round(var[x] * 100, 1)
    
#         try:
#             data = open(f'{ticker}.png', 'rb').read() # read bytes from file
#             data_base64 = base64.b64encode(data)  # encode to base64 (bytes)
#             data_base64 = data_base64.decode()    # convert bytes to string
#             html = '<img src="data:image/jpeg;base64,' + data_base64 + '">' # embed in html     
            
#             mail.HTMLBody =  mail.HTMLBody + html + ("<br>")
#         except:
#             print(f"Price chart not attached for {ticker}")
#             pass
        
#         try:
#             data = open(f'{ticker}_fin.png', 'rb').read() 
#             data_base64 = base64.b64encode(data)  
#             data_base64 = data_base64.decode()    
#             html = '<img src="data:image/jpeg;base64,' + data_base64 + '">'      
            
#             mail.HTMLBody =  mail.HTMLBody + html
        
#         except:
#             mail.HTMLBody =  mail.HTMLBody + ("<br><hr/><br>")
#             print(f"Financial chart not attached for {ticker} \n")
#             continue
        
#         mail.HTMLBody = mail.HTMLBody + (f'<h3><a href="{var["website"]}" style="color:black">{ticker}</a></h3>') + var["longBusinessSummary"] + ("<br><br>")

#         mail.HTMLBody = mail.HTMLBody + (f'<table style="width:100%">\
#               <tr>\
#                 <th style="text-align:left; font-size:17px"><u>Basic</u></th>\
#                 <th style="text-align:left; font-size:17px"><u>Ratios</u></th>\
#                 <th style="text-align:left; font-size:17px"><u>Margins</u></th>\
#                 <th style="text-align:left; font-size:17px"><u>Key Numbers</u></th>\
#               </tr>\
#         \
#               <tr>\
#                 <td><li><b>Sector</b> - {var["sector"]}: {var["industry"]}</li></td>\
#                 <td><li><b>PE (TTM/ Fwd)</b> - {var["trailingPE"]}  / {var["forwardPE"]} </li></td>\
#                 <td><li><b>Gross Margin</b> - {var["grossMargins"]}</li></td>\
#                 <td><li><b>Cash</b> - {var["totalCash"]} {var["financialCurrency"]}</li></td>\
#               </tr>\
#         \
#               <tr>\
#                 <td><li><b>Market Cap</b> - {var["marketCap"]} {var["currency"]}</li></td>\
#                 <td><li><b>EV/EBITDA</b> - {var["enterpriseToEbitda"]}</li></td>\
#                 <td><li><b>Operating Margin</b> - {var["operatingMargins"]}</li></td>\
#                 <td><li><b>Debt</b> - {var["totalDebt"]} {var["financialCurrency"]}</li></td>\
#               </tr>\
#         \
#               <tr>\
#                 <td><li><b>Average Volume</b> - {var["averageVolume"]}</li></td>\
#                 <td><li><b>ROE</b> - {var["returnOnEquity"]}</li></td>\
#                 <td><li><b>Profit Margin</b> - {var["profitMargins"]}</li></td>\
#               </tr>\
#         \
#               <tr>\
#                 <td><li><b>Avg 10D Vol</b> - {var["averageDailyVolume10Day"]}</li></td>\
#                 <td><li><b>ROA</b> - {var["returnOnAssets"]}</li></td>\
#                 <td><li><b>D/E</b> - {var["debtToEquity"]}</li></td>\
#               </tr>\
#         \
#               <tr>\
#                 <td><li><b>Reporting Currency</b> - {var["financialCurrency"]}</li></td>\
#                 <td><li><b>Div Yield/ Payout</b> - {var["dividendYield"]} / {var["payoutRatio"]}</li></td>\
#               </tr>\
#         \
#             </table>') + ("<br><hr/><br>")
        
#     mail.Display(False)
#     mail.Send()
#     print("Email sent!")

#%% EXTRA CODE

# sector/ industry/ longBusinessSummary/ revenueGrowth/ targetLowPrice/ targetMedianPrice/ targetHighPrice
# earningsGrowth/ earningsQuarterlyGrowth/ finacialCurrency/ priceToBook/ trailingPE/ forwardPE/ pegRatio/ trailingPegRatio
# averageDailyVolume10Day/ averageVolume/ dividendYield/ trailingAnnualDividendRate/ marketCap
# grossMargins/ operatingMargins/ profitMargins
# returnOnEquity/ returnOnAssets

# import yfinance as yf
# stock = yf.Ticker(ticker)
# try:
#     biz = s1tock.info['longBusinessSummary']
#     website = stock.info['website']
#     curr_local = stock.info['currency']
#     #Col 1
#     sector = stock.info['sector']
#     industry = stock.info['industry']
#     mkt_cap = stock.info['marketCap']
#     avg_vol = stock.info['averageVolume']
#     curr = stock.info['financialCurrency']
#     avg_10d_vol = stock.info['averageDailyVolume10Day']
#     #Col 2
#     pe = round(stock.info['trailingPE'], 1)
#     fwd_pe = round(stock.info['forwardPE'], 1)
#     ev_ebitda = stock.info['enterpriseToEbitda']
#     roe = stock.info['returnOnEquity']
#     roa = stock.info['returnOnAssets']
#     div_yield = stock.info['dividendYield']
#     div_payout = stock.info['payoutRatio']
#     #Col 3
#     gross_mar = stock.info['grossMargins']
#     op_mar = stock.info['operatingMargins']
#     np_mar = stock.info['profitMargins']
#     de_ratio = stock.info['debtToEquity']
#     #Col 4
#     cash = stock.info['totalCash']
#     debt = stock.info['totalDebt']
# except:
#     print(f"{stock} metrics failed to load")
#     continue

# mail.HTMLBody = mail.HTMLBody + ('<main>\
#   <h2>Lets learn about indentation</h2>\
#   <p>This is indentation</p>\
# </main>')

# mail.HTMLBody = mail.HTMLBody + ('<body>\
#     <h1 style="color: green">GeeksforGeeks</h1>\
#     <b>How to insert spaces/tabs in text using HTML/CSS?</b>\
#       \
#     <p>This is a &nbsp; regular space.</p>\
#     <p>This is a &ensp; two spaces gap.</p>\
#     <p>This is a &emsp; four spaces gap.</p>\
# </body>')


# mail.HTMLBody = mail.HTMLBody + ('\
# <ol>\
#   <li>Drive 1.2 miles and turn left on Cherry lane</li>\
#   <li>Drive 4.5 miles and turn right on Sycamore Rd.</li>\
#   <li>Drive 400 feet and stop at the light</li>\
#   <li>Turn left at the light</li>\
#   <li>Arrive at the destination on your right</li>\
# </ol'>

# mail.HTMLBody = mail.HTMLBody + ('<html> \
#  <head> \
#     <style> \
#     { \
#         box-sizing: border-box; \
#     } \
#     /* Set additional styling options for the columns*/ \
#     .column { \
#     float: left; \
#     width: 50%; \
#     } \
#  \
#     .row:after { \
#     content: ""; \
#     display: table;  \
#     clear: both;\
#     }\
#     </style>\
#  </head>\
#  <body>\
#     <div class="row">\
#         <div class="column" style="background-color:#FFB695;">\
#             <h2>Column 1</h2>\
#             <p>Data..</p>\
#         </div>\
#         <div class="column" style="background-color:#96D1CD;">\
#             <h2>Column 2</h2>\
#             <p>Data..</p>\
#         </div>\
#     </div>\
#  </body>\
# </html>')

# mail.Send()
# print("Email sent!")