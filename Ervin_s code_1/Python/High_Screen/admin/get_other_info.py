'''
Generate other financial info for a list of stocks

TODO:
    - Why 522 HK/ 704 HK never get description. Suspect leading 0

'''

from urllib import request, parse
from bs4 import BeautifulSoup

# Extract stock description from MarketWatch
def get_descrip_MW(ticker, country):
    url = f'https://www.marketwatch.com/investing/stock/{ticker}/company-profile?countrycode=au&mod=mw_quote_tab'
    response = request.urlopen(url)
    html = BeautifulSoup(response, 'html.parser')
    
    descrip_element = html.find('p', class_='description__text')
    description = descrip_element.text if descrip_element else '-'

    return description            

# Extract stock description from TradingView
def get_descrip_TV(symbol, market):
    if market == '':
        url = f'https://www.tradingview.com/symbols/{symbol}/'
    else:
        url = f'https://www.tradingview.com/symbols/{market}-{symbol}/'
    response = request.urlopen(url)
    html = BeautifulSoup(response, 'html.parser')
    
    descrip_elements = html.select('p[class*=content]')
    description = descrip_elements[0].text if descrip_elements else '-'

    return description



#------- TO IMPLEMENT ------------

# def get_descrip(ticker, market):
#     def get_descrip_MW(ticker):
#         if market == 'USA':
#             country = 'us'
#         url = f'https://www.marketwatch.com/investing/stock/{ticker}/company-profile?countrycode={country}&mod=mw_quote_tab'
#         response = request.urlopen(url)
#         html = BeautifulSoup(response, 'html.parser')
        
#         descrip_element = html.find('p', class_='description__text')
#         description = descrip_element.text if descrip_element else '-'
    
#         return description            
    
#     def get_descrip_TV(ticker):        
#         if market == 'Hong Kong':
#             exchange = 'HKEX'
#         elif market == 'Australia':
#             exchange = 'ASX'
#         elif market == 'Japan':
#             exchange = 'TSE'
            
#         url = f'https://www.tradingview.com/symbols/{exchange}-{ticker}/'
#         response = request.urlopen(url)
#         html = BeautifulSoup(response, 'html.parser')
        
#         descrip_elements = html.select('p[class*=content]')
#         description = descrip_elements[0].text if descrip_elements else '-'
        
#         return description
    
#     if market == 'USA':
#         return get_descrip_MW(ticker)
#     else:
#         return get_descrip_TV(ticker)

    
#%% EXTRA CODE

# def get_descrip_YF():
    # test = YahooFinancials('1332.T', concurrent=True, max_workers=100).get_stock_profile_data() --> longbusinesssummary
    # pass
