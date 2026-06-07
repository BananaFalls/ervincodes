'''
**WORKING CODE
Extract Korean stocks from marketwatch

TODO:
    - Extract symbols in bracket to another column in dataframe
    
'''

import os
import requests
import pandas as pd
from bs4 import BeautifulSoup

markets = ['south-korea']#, 'singapore']
for market in markets:
    tables = []
    page_number = 1
    base_url = f"https://www.marketwatch.com/tools/markets/stocks/country/{market}/"

    # Loop through until tables are not found
    while True:
        url = base_url + str(page_number)
        print(f"Scraping page {page_number} for {market}")
        
        response = requests.get(url)
        soup = BeautifulSoup(response.content, "html.parser")
        table = soup.find("table") # Find the table on the page
        df = pd.read_html(str(table))[0] # Convert the HTML table to a DataFrame

        if df.shape[0] < 1: # Check if the table is found
            break
    
        # Append the DataFrame to the list
        tables.append(df)
        page_number += 1

    combined_df = pd.concat(tables) # Combine the tables into a single DataFrame
    combined_df.reset_index(drop=True, inplace=True) # Reset the index of the combined DataFrame
 
    os.chdir('C:\\Users\\' + os.getlogin() + '\\OneDrive\\Ervin\\Python\\Signals_DB')
    combined_df.to_csv(f'stock_lists/{market}_stocks.csv', encoding='utf-8-sig') # Save as csv
    
#%%
'''
Extract SG stocks from SGX
'''
import os
import shutil
import time
import pandas as pd
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains

os.chdir('C:\\Users\\' + os.getlogin() + '\\OneDrive\\Ervin\\Python\\Signals_DB')
from admin.chromedriver_ver import GetChromedriver

os.environ['CHROME_DRIVER_EXECUTABLE'] = "C:\\Users\\Jeremyojy\\chromedriver\\chromedriver.exe"
executable_path = os.environ['CHROME_DRIVER_EXECUTABLE']

# Update chromedriver to latest versoin
get_chromedriver = GetChromedriver()
get_chromedriver.download_extract()

download_dir = "C:\\Users\\Jeremyojy\\Downloads\\"
target_dir = "C:\\Users\\Jeremyojy\\OneDrive\\Ervin\\Python\\Signals_DB\\stock_lists"

url = 'https://investors.sgx.com/stock-screener'

chrome_options = Options()
# chrome_options.add_argument("--headless")
browser = webdriver.Chrome(executable_path=executable_path, options=chrome_options)
browser.maximize_window()
browser.get(url)
browser.implicitly_wait(5)

try:
    # Get selenium to click to remove the popup
    actions = ActionChains(browser)
    actions.move_by_offset(500, 0).click().perform()   # Move the mouse cursor to the specified offset on the right side

    # Click triple dots, then click 'download'
    click_element = browser.find_element(By.CSS_SELECTOR, 'button[class="sgx-data-model-tool--button sgx-button--low-emp sgx-icon widget-stock-screener-toolbar-button--more-actions"]')
    click_element.click()
    download_element = browser.find_element(By.CSS_SELECTOR, "a.sgx-base-text-body-14.sgx-context-menu-item[data-id='download'][data-action='click']")    
    download_element.click()
   
    time.sleep(10) #Allocate time to wait for download to complete
except Exception as e:
    print(str(e))

files = os.listdir(download_dir)
latest_file = max([os.path.join(download_dir, f) for f in files], key=os.path.getmtime)
print(f"\n Downloaded {latest_file}")

# Save the file from downloads to onedrive folder
if 'SGX' in os.path.basename(latest_file):
    destination_file = os.path.join(target_dir, 'singapore_stocks.csv')
    shutil.move(latest_file, destination_file)
    print("File transferred successfully.")
else:
    print("Latest file is not the SGX stock list")

# Close the browser
browser.quit()