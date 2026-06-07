'''
Extracting .csv file from TradingView screener where screening criteria can be manipulated
'''

import os
import argparse
import shutil
import time
import datetime
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager

## For testing purposes
# markets ={'USA': 'america', 'Australia': 'australia', 'Hong Kong': 'hongkong', 'Singapore': 'singapore', 'Thailand': 'thailand' , 'Japan': 'japan', 'South Korea': 'korea'}
# market = 'USA'
# column_setup = "Intraday Screen"
# screen = "Intraday - AVAT"
# scrape_interval = 60

''' 
Initiate driver 
'''
def initiate_screener(market, column_setup = "Intraday Screen", screen = "Intraday - AVAT"):
    options = Options()
    
    # Set the path to the Chrome user data directory
    user_data_dir = os.path.join(os.path.expanduser('~'), '.config', 'google-chrome-avat')
    # Add option for path to user profiles
    options.add_argument(f'user-data-dir={user_data_dir}')
    # Specify the profile
    options.add_argument("profile-directory=Default")
    # Required for Linux
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    # Hide automation flags
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)

    # Launch Chrome with the specified options
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    driver.get('https://www.tradingview.com/screener/')
    driver.maximize_window()
    time.sleep(7)
    
    # Handler to close any pop-ups
    try:
        close_element = driver.find_element(By.CSS_SELECTOR, '[data-name="close"]')
        close_element.click()
        time.sleep(1)
    except:
        pass

    ''' Select market '''
    driver.find_element(By.CSS_SELECTOR, '[data-qa-id="screener-pills-market-pill"]').click()
    time.sleep(1)

    data_market = markets[market]
    driver.find_element(By.CSS_SELECTOR, f'[data-qa-id="screener-pills-market-pill__{data_market}"]').click()
    time.sleep(1)

    ''' Select column setup '''
    driver.find_element(By.CSS_SELECTOR, '[data-qa-id="screener-add-column-button"]').click()
    time.sleep(1)

    driver.find_element(By.CSS_SELECTOR, f'[title="{column_setup}"]').click()
    time.sleep(1)

    ''' Select screen '''
    driver.find_element(By.CSS_SELECTOR, '[data-name="screener-topbar-screen-title"]').click()
    time.sleep(1)

    driver.find_element(By.XPATH, f'//*[@data-qa-id="screener-popover-recent-screens-item" and contains(., "{screen}")]').click()
    time.sleep(1)

    time.sleep(5) # Delay to let data load
    
    # Minimize the browser window
    driver.minimize_window()
    return driver


'''
Function to store .csv file in appropriate folder
'''
def locate_store_download(market, screen, download_dir, target_dir):
    country = markets[market]
    screen = screens[screen]
    current_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Navigate to downloads folder
    files = os.listdir(download_dir)
    # Locates latest download
    latest_file = max([os.path.join(download_dir, f) for f in files], key=os.path.getmtime)
    print(f"\n[{current_time}] Downloaded {latest_file}")

    # Move file from downloads to python folder
    if country in os.path.basename(latest_file):
        destination_file = os.path.join(target_dir, f'{country}_{screen}.csv')
        shutil.move(latest_file, destination_file) # Shifts latest download to python folder
        print(f"==> {country}_{screen}.csv transferred successfully.")
    else:
        print("!! Latest file in downloads folder is not a TradingView screen !!")
        

'''
Main script - Download .csv file at every scrape interval mark. If scrape interval is 60, it scrapes on every minute mark e.g. 9:03am, 9:04am
'''
def main(market, column_setup, screen, scrape_interval):
    while True:
        try:
            driver = initiate_screener(market, column_setup, screen)
            first_pass = True
    
            while True:
                try:
                    #Calculate time until next minute
                    current_time = time.localtime()
                    seconds_until_next_interval = scrape_interval - current_time.tm_sec
                    
                    if first_pass:
                        print(f"{seconds_until_next_interval} seconds till next {scrape_interval} mark")
                        first_pass = False
                        
                    # Wait until the next minute mark
                    time.sleep(seconds_until_next_interval)
                    
                    # Handler to close any pop-ups
                    try:
                        close_selector = '[data-name="close"]'
                        close_element = driver.find_element(By.CSS_SELECTOR, close_selector)
                        close_element.click()
                    except:
                        pass
                    
                    # Locate download button
                    download_element = driver.find_element(By.CSS_SELECTOR, '[data-qa-id="screener-screen-actions-export-csv"]')
                    # CLick element to download .csv file
                    download_element.click()
                   
                    time.sleep(8) #Allocate time to wait for download to complete
                    
                    # Move file to python folder
                    locate_store_download(market, screen, download_dir, target_dir)
                    
                except Exception as e:
                    #TODO: If error, send telegram alert
                    print(str(e))
                    driver.quit()
                    break
                    
        except Exception as e:
            #TODO: If error for more than 3 times, send email alert
            print(str(e))


if __name__ == "__main__":
    ''' Parameters for command prompt '''
    parser = argparse.ArgumentParser(description="Download CSV files from a website.")
    parser.add_argument("market", choices=["USA", "Australia", "Hong Kong", "Singapore", "Thailand", "Japan", "South Korea"],
                        help="Select the market to download data for")
    parser.add_argument("--column_setup", default="Intraday Screen", help="Specify the column setup")
    parser.add_argument("--screen", default="Intraday - AVAT", help="Specify the screen")
    parser.add_argument("--scrape_interval", default=60, type=int, help="Specify the interval for scraping")

    args = parser.parse_args()
    
    ''' Define global variables '''
    # Defined based on TradingView settings
    markets = {'USA': 'america', 'Australia': 'australia', 'Hong Kong': 'hongkong', 'Singapore': 'singapore', 'Thailand': 'thailand' , 'Japan': 'japan', 'South Korea': 'korea'}
    screens = {'Intraday - AVAT': 'AVAT', 'Gappers': 'gappers'}

    ### ** Use this when executing real script through .bat file
    # Get the directory where the current .py file is located
    current_directory = os.path.dirname(__file__)
    download_dir = os.path.join(os.path.expanduser('~'), 'Downloads', '')
    target_dir = os.path.join(current_directory, 'screens')

    '''Run main script'''
    main(args.market, args.column_setup, args.screen, args.scrape_interval)
    
    ## For testing purposes, use hardcoded directories below
    # download_dir = f"C:\\Users\\{os.getlogin()}\\Downloads\\"
    # target_dir = "C:\\Users\\ervin\\Documents\\Projects\\AlgoStrats\\AVAT\\screens"
    # target_dir = "C:\\Users\\oasis\\Desktop\\Python\\AlgoTrading\\AVAT_Breakout" # For aus oasis computer
        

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