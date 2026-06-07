'''
Scrape TradingView for 52-week high sheets for different markets

TODO:
    - Click 'load more' for markets that have many names like Japan

'''

import os
import time 
import argparse
import pandas as pd
import datetime as dt
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from openpyxl import load_workbook, Workbook

from admin.mail import email_error 

def daily_scrape(markets):
    for market in markets:
        urls = [f'https://www.tradingview.com/markets/stocks-{market}/market-movers-52wk-high/']
        
        # Change date to one day ago for US scrape because scrape will be the next day local time
        if market == 'usa':
            today_date = (dt.datetime.now() - dt.timedelta(days=1)).strftime("%Y-%m-%d")
        else:
            today_date = dt.datetime.now().strftime("%Y-%m-%d")
        
        for url in urls:
            driver.get(url)
            time.sleep(2.5)
        
            screen = url.split('/')[-2].split('-')
            screen = screen[-2] + '-' + screen[-1]
            file_base_name = market + '-' + screen
            print(f'Scraping {url}...')
            
            soup = BeautifulSoup(driver.page_source, "html.parser")
            # content = soup.find_all('a', class_=lambda x: 'apply-common-tooltip tickerNameBox-GrtoTeat' in x) #Find tickers by element
            content = soup.find_all('a', class_='apply-common-tooltip tickerNameBox-GrtoTeat tickerName-GrtoTeat') 
            tickers = [i.text for i in content]
            content = soup.find_all('sup', class_='apply-common-tooltip') #Find Names by element
            names = [i.text for i in content]
         
            df = pd.read_html(driver.page_source)[1]
            df[df.columns[0]] = tickers
            df.insert(1, "Name", names)
            df = df[['Symbol', 'Name']]
            
            df.to_csv(f'daily_csv/{today_date}_{file_base_name}.csv', encoding='utf-8-sig')       
            print(f"Saved 52-week High .csv for {market} for {today_date}")
            
            # Open compiled workbook or create new workbook if it doesn't exist
            try:
                workbook = load_workbook(f'compiled_screens/{market}_{screen}_compiled.xlsx')
            except:
                workbook = Workbook()

            # Add data to new worksheet in workbook
            worksheet = workbook.create_sheet(today_date, 0)
            worksheet.append(list(df.columns))
            for row in df.values:
                worksheet.append(list(row))

            workbook.save(f'compiled_screens/{market}_{screen}_compiled.xlsx')

    driver.quit()
   
if __name__ == "__main__":
    print("====== Scraping 52-Week Highs for Other Markets =======")

    ''' Parameters for command prompt '''
    parser = argparse.ArgumentParser(description="Scrape TradingView for 52-week highs for different markets")
    parser.add_argument("markets", choices=['australia', 'japan', 'hong-kong', 'usa'], nargs='+',
                        help="Select the market to scrape")
    args = parser.parse_args()

    # Get the directory where the current .py file is located
    current_directory = os.path.dirname(__file__)
    os.chdir(current_directory)
    # os.chdir('C:\\Users\\' + os.getlogin() + '\\Desktop\\Python\\High_Screen') # For testing purposes
    
    # Initiate chrome through selenium
    chrome_options = Options()
    chrome_options.add_argument("--headless")
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=chrome_options)
    driver.implicitly_wait(5)
    driver.maximize_window()
    
    '''Run main script'''
    try:
        daily_scrape(args.markets)
    except Exception as e:
        email_error('52-week TradingView Scrape - Others', e)
 

#%%
# import os
# import time 
# import datetime as dt
# import pandas as pd
# from bs4 import BeautifulSoup
# import chromedriver_autoinstaller
# from selenium import webdriver
# from openpyxl import load_workbook, Workbook

# os.chdir('C:\\Users\\' + os.getlogin() + '\\OneDrive\\Ervin\\Python\\Signals_DB')
# from admin.mail import email_error 


# def setup_chrome_driver():
#     # Automatically download and install the appropriate version of ChromeDriver
#     chromedriver_autoinstaller.install(cwd=True)

#     # Create a ChromeDriver instance
#     chrome_options = webdriver.ChromeOptions()
    
#     # Add any necessary options to the ChromeOptions object
#     # chrome_options.add_argument("--headless")
#     driver = webdriver.Chrome(options=chrome_options)

#     return driver

# def daily_scrape(browser):
#     browser.implicitly_wait(5)
#     browser.maximize_window()
#     today_date = dt.datetime.now().strftime("%Y-%m-%d")

#     markets = ['thailand', 'singapore', 'hong-kong', 'korea', 'australia']
#     for market in markets:
#         urls = [f'https://www.tradingview.com/markets/stocks-{market}/market-movers-52wk-high/',
#                 f'https://www.tradingview.com/markets/stocks-{market}/market-movers-gainers/']
        
#         for url in urls:
#             browser.get(url)
#             time.sleep(2.5)
        
#             screen = url.split('/')[-2].split('-')
#             screen = screen[-2] + '-' + screen[-1]
#             file_base_name = market + '-' + screen
#             print(f'Scraping {url}...')
            
#             soup = BeautifulSoup(browser.page_source, "html.parser")
#             content = soup.find_all('a', class_=lambda x: 'apply-common-tooltip tickerNameBox' in x) #Find tickers by element
#             tickers = [i.text for i in content]
#             content = soup.find_all('sup', class_='apply-common-tooltip') #Find Names by element
#             names = [i.text for i in content]
            
#             df = pd.read_html(browser.page_source)[1]
#             df[df.columns[0]] = tickers
#             df.insert(1, "Name", names)
#             df = df[['Symbol', 'Name']]
            
#             df.to_csv(f'daily_csv/{today_date}_{file_base_name}.csv', encoding='utf-8-sig')       
            
#             # Open compiled workbook or create new workbook if it doesn't exist
#             try:
#                 workbook = load_workbook(f'compiled_screens/{market}_{screen}_compiled.xlsx')
#             except Exception as e:
#                 print(str(e))
#                 workbook = Workbook()

#             # Add data to new worksheet in workbook
#             worksheet = workbook.create_sheet(today_date, 0)
#             worksheet.append(list(df.columns))
#             for row in df.values:
#                 worksheet.append(list(row))

#             workbook.save(f'compiled_screens/{market}_{screen}_compiled.xlsx')

#     browser.quit()
   
# if __name__ == "__main__":
#     driver = setup_chrome_driver()
#     driver.get("https://www.google.com")
    
#     # try:
#     #     daily_scrape(driver)
#     # except Exception as e:
#     #     print(str(e))
#     #     email_error('Daily Scrape', e)

#%%
#-------------- USEFUL CODE ------------------

# for i in ['USD', 'SGD', 'THB', 'HKD']:
            #     df['Price'] = df['Price'].str.replace(i, '')
            # df['Price'] = df['Price'].astype(float)