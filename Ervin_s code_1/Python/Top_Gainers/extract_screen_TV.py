'''
Extracting top gainres .csv file from TradingView screener 

TODO: 
    - Use lower timeframe chart (1Y)
    - Change parameters to use 10/20 SMA -> Might have to change mpl finance code
'''

import os
import argparse
import shutil
import time
import datetime
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By

'''
Get the directory where the current .py file is located
'''
# *Use this when executing real script through .bat file
current_directory = os.path.dirname(__file__)
os.chdir(current_directory) 
# os.chdir('C:\\Users\\' + os.getlogin() + '\\Desktop\\Python\\Top_Gainers')

from admin.mail import email_error

# # For testing purposes
# markets ={'USA': 'america', 'Australia': 'australia', 'Hong Kong': 'hongkong', 'Singapore': 'singapore', 'Thailand': 'thailand' , 'Japan': 'japan', 'South Korea': 'korea'}
# market = 'USA'
# column_setup = "Default (US)"
# screen = "Intraday - Top Gainers (US)"

''' 
Initiate driver 
'''
def initiate_screener(market, column_setup = "Default (US)", screen = "Intraday - Top Gainers (US)"):
    options = Options()
    
    # Set the path to the Chrome user data directory
    user_data_dir = f"C:\\Users\\{os.getlogin()}\\AppData\Local\\Google\\Chrome\\User Data" # Edge: "C:\Users\oasis\AppData\Local\Microsoft\Edge\User Data"
    # Add option for path to user profiles
    options.add_argument(f'user-data-dir={user_data_dir}')
    # Specify the profile     
    options.add_argument("profile-directory=Automation")
    
    # Launch Chrome with the specified options
    driver = webdriver.Chrome(options=options)
    driver.get('https://www.tradingview.com/screener/')
    driver.maximize_window()
    time.sleep(7)
    
    # Handler to close any pop-ups
    try:
        close_selector = '[data-name="close"]'
        close_element = driver.find_element(By.CSS_SELECTOR, close_selector)
        close_element.click()
        time.sleep(1)
    except:
        pass
    
    ''' Select market(s) '''
    markets_selector = '[data-name="screener-markets"][data-role="button"]'
    markets_element = driver.find_element(By.CSS_SELECTOR, markets_selector)
    markets_element.click()
    time.sleep(1)
    
    # Find "Multi-select" element
    label_element = driver.find_element(By.XPATH, '//label[text()="Multi-select"]')
    # Find the subsequent <input> element with role="switch"
    switch_input_element = label_element.find_element(By.CSS_SELECTOR, 'input[role="switch"]')
    # Get the value of the aria-checked attribute
    switch_value = switch_input_element.get_attribute("aria-checked")
    
    if switch_value == "true":    
        switch_input_element.click()
    
    ## Choose market
    data_market = markets[market]
    market_selector = f'div.wrap-XLXs8O7w[data-market="{data_market}"]'
    market_element = driver.find_element(By.CSS_SELECTOR, market_selector)
    market_element.click()
    time.sleep(1)
    
    ## Apply country settings
    apply_element = driver.find_element(By.XPATH, '//span[text()="Apply"]')
    apply_element.click()
    time.sleep(1)
    
    ''' Select column setup '''
    # Open column setup dropdown list
    columns_selector = '[data-name="screener-field-sets"][data-role="button"]'
    columns_element = driver.find_element(By.CSS_SELECTOR, columns_selector)
    columns_element.click()
    time.sleep(1)
    
    # Choose column setup 
    column_selector = f'[title="{column_setup}"]'
    column_element = driver.find_element(By.CSS_SELECTOR, column_selector)
    column_element.click()
    time.sleep(1)
    
    ''' Select screen '''
    # Open screen filters dropdown list
    screens_selector = '[data-name="screener-filter-sets"][data-role="button"]'
    screens_element = driver.find_element(By.CSS_SELECTOR, screens_selector)
    screens_element.click()
    time.sleep(1)
    
    # Choose screen
    screen_element = driver.find_element(By.XPATH, f'//span[text()="{screen}"]/ancestor::div[contains(@class, "tv-dropdown-behavior__item")]')
    screen_element.click()
    time.sleep(1)
    
    #TODO: Use more elegant way to wait for screener to finish loading
    time.sleep(10) # Delay to let data load

    return driver


'''
Function to store .csv file in appropriate folder
'''
def locate_store_download(market, screen, download_dir, target_dir):
    country = markets[market]
    screen = screens[screen]
    if market == 'USA':
        scan_date = (datetime.datetime.now() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
    else:
        scan_date = datetime.datetime.now().strftime("%Y-%m-%d")

    # Navigate to downloads folder
    files = os.listdir(download_dir)
    # Locates latest download
    latest_file = max([os.path.join(download_dir, f) for f in files], key=os.path.getmtime)
    print(f"\nDownloaded {latest_file}")

    # Move file from downloads to python folder
    if country in os.path.basename(latest_file):
        destination_file = os.path.join(target_dir, f'{country}_{scan_date}.csv')
        shutil.move(latest_file, destination_file) # Shifts latest download to python folder
        print(f"==> {country}_{screen}.csv transferred successfully.")
    else:
        print("!! Latest file in downloads folder is not a TradingView screen !!")
        

'''
Main script - Download .csv file at every scrape interval mark. If scrape interval is 60, it scrapes on every minute mark e.g. 9:03am, 9:04am
'''
def main(market, column_setup, screen):
    driver = initiate_screener(market, column_setup, screen)
    try: 
        # Handler to close any pop-ups
        try:
            close_selector = '[data-name="close"]'
            close_element = driver.find_element(By.CSS_SELECTOR, close_selector)
            close_element.click()
        except:
            pass
        
        # Locate download button
        download_element = driver.find_element(By.CSS_SELECTOR, 'div.tv-screener-toolbar__button--export[data-name="screener-export-data"]')
        # CLick element to download .csv file
        download_element.click()
       
        time.sleep(10) #Allocate time to wait for download to complete
        
        # Move file to python folder
        locate_store_download(market, screen, download_dir, target_dir)
        
    except Exception as e:
        #TODO: If error, send telegram alert
        print(str(e))
        driver.quit()
    

if __name__ == "__main__":
    ''' Parameters for command prompt '''
    parser = argparse.ArgumentParser(description="Download CSV files from a website.")
    parser.add_argument("market", choices=["USA", "Australia", "Hong Kong", "Singapore", "Thailand", "Japan", "South Korea"],
                        help="Select the market to download data for")
    parser.add_argument("--column_setup", default="Default (US)", help="Specify the column setup")
    parser.add_argument("--screen", default="Intraday - Top Gainers (US)", help="Specify the screen")

    args = parser.parse_args()
    
    ''' Define global variables '''
    # Defined based on TradingView settings
    markets = {'USA': 'america', 'Australia': 'australia', 'Hong Kong': 'hongkong', 'Singapore': 'singapore', 'Thailand': 'thailand' , 'Japan': 'japan', 'South Korea': 'korea'}
    screens = {'Intraday - Top Gainers (US)': 'TopGainers', 'Intraday - AVAT': 'AVAT', 'Gappers': 'gappers'}

    ## Get the directory where the current .py file is located
    # ** Use this when executing real script through .bat file
    current_directory = os.path.dirname(__file__)
    download_dir = f"C:\\Users\\{os.getlogin()}\\Downloads\\"
    target_dir = os.path.join(current_directory, 'screens')
    
    # # For testing purposes, use hardcoded directories below
    # download_dir = f"C:\\Users\\{os.getlogin()}\\Downloads\\"
    # target_dir = "C:\\Users\\Jeremyojy\\Desktop\\Python\\Top_Gainers\\screens"
     
    print(f"======= Processing Top Gainers for {args.market} Today =======")
    
    '''Run main script'''
    try:
        main(args.market, args.column_setup, args.screen)
    except Exception as e:
        email_error(f'Top Gainers ({args.market})', e)

#%% EXTRA CODES

''' Method #2: Using schedule

# def scrape_and_download():
#     try:        
#         # Find and click on the download button element
#         download_element = driver.find_element(By.CSS_SELECTOR, 'div.tv-screener-toolbar__button--export[data-name="screener-export-data"]')
#         download_element.click()
        
#         time.sleep(5)  # Allocate time to wait for download to complete
        
#     except Exception as e:
#         print(str(e))

# # Schedule the scraping function to run every 60 seconds
# schedule.every(60).seconds.do(scrape_and_download)

# while True:
#     schedule.run_pending()
#     time.sleep(1)
'''

''' Method #3: Using 'threading'

# def scrape_and_download():
#     try:
#         # Navigate to the desired page
#         driver.get('https://www.tradingview.com/screener/')
#         time.sleep(10)
        
#         # Find and click on the download button element
#         download_element = driver.find_element(By.CSS_SELECTOR, 'div.tv-screener-toolbar__button--export[data-name="screener-export-data"]')
#         download_element.click()
        
#         time.sleep(5)  # Allocate time to wait for download to complete
        
#     except Exception as e:
#         print(str(e))

# def periodic_scraping(interval_seconds):
#     while True:
#         scrape_and_download()
#         time.sleep(interval_seconds)

# # Create a separate thread for periodic scraping
# scraping_thread = threading.Thread(target=periodic_scraping, args=(60,))
# scraping_thread.start()
'''


''' Extra Code: To select/unselect multiple-countries
# country_dict = {"sg":"singapore", "hk":"hongkong", "th":"thailand"}

# countries = driver.find_elements(By.CSS_SELECTOR, 'span[data-country]')
# # Loop through the found elements and extract their attribute values
# for i in countries:
#     country = i.get_attribute('data-country')
#     print(f"Country: {country}")
    
#     if country != "hk":
#         country_long = country_dict[country]
#         selector = f'div[data-market="{country_long}"]'
#         unselect_country = driver.find_element(By.CSS_SELECTOR, selector)
#         unselect_country.click()
#         time.sleep(2)
'''