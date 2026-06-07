"""
This script scrapes trading view 52 weeks high page and updates an excel sheet
with new names and their data if they exceed a volume threshold

1. reads in input url
2. checks for new names that exceed volume threshold based on history period
3. cleans the data of new names based on predefined excel columns
4. appends new names to excel sheet

helper files:
excel_row.csv: updates last row of excel sheet so appending can be done without parsing entire sheet
history.csv: updates the names that have appeared in the excel sheet within the history period to determine new names
             a new row is created each day, regardless if there are new names.
             when no. of rows > history period, oldest row will be deleted
headers.xlsx: template excel header file with predefined columns

"""

from datetime import datetime
import time
import os
import pandas as pd
import csv
import shutil
import sys
import logging
import traceback

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException

from openpyxl import load_workbook
from openpyxl.styles import PatternFill
from openpyxl.styles import NamedStyle

from helpers import chromedriver_helper

#------------------------------------------ MACROS ------------------------------------------
TABS = {
    "overview": "overview",
    "performance": "performance",
    "valuation": "valuation",
    "dividends": "dividends",
    "profitability": "profitability",
    "income_statement": "incomeStatement",
    "balance_sheet": "balanceSheet",
    "cash_flow": "cashFlow",
    # "technicals": "technicals"
}

#based on df_raw (tradingview)
KEEP_COLUMNS = { 
    "overview": [0,10,5,3,4],
    "performance": [1,2,3,4,5,6,7,8,9,10,11],
    "valuation": [3,5,6,7,8,9,10,12,13],
    "dividends": [3,5],
    "profitability": [1,2,3,4,5,7,8],
    "income_statement": [1,3,5,6,8],
    "balance_sheet": [3,6,7,10],
    "cash_flow": [1,4] 
}

# based on df_filtered before transfer
NEW_KEYS = [ 
    "basic",
    "price",
    "valuation",
    "others",
    "returns",
    "latest_earnings",
    "balance_sheet",
    "cash_flow"
]

EXCEL_KEYS_ORDER = [
    "basic", 
    "price", 
    "valuation", 
    "latest_earnings", 
    "balance_sheet",
    "returns",
    "cash_flow",
    "others"
]

# based on df_filtered after transfer
NON_PERCENTAGE_COLUMNS = [-2,[0,2],-2,[0,1,2,3],-2,-1,-2,-1] #-2 -> all non percentage, -1 -> all percentage


############### USER VARIABLES ###############
CHROMEDRIVER_DIR = r"C:\Users\Jeremyojy\Desktop\Python\Vanessa\helpers\drivers"
URL = "https://www.tradingview.com/markets/stocks-singapore/market-movers-52wk-high/" # website to scrape
VOL_THRESHOLD = 0.7 # million
HISTORY_DAYS = 14 # period to track new names (days)

EXCEL_PATH = r"C:\Users\Jeremyojy\Desktop\Python\Vanessa\Daily_Scrape.xlsx"
HISTORY_CSV_PATH = r"C:\Users\Jeremyojy\Desktop\Python\Vanessa\helpers\history.csv"
EXCEL_ROW_CSV_PATH = r"C:\Users\Jeremyojy\Desktop\Python\Vanessa\helpers\excel_row.csv"
EXCEL_TEMPLATE_PATH = r"C:\Users\Jeremyojy\Desktop\Python\Vanessa\helpers\headers.xlsx"
LOGS_DIR = r"C:\Users\Jeremyojy\Desktop\Python\Vanessa\helpers\Logs"






#------------------------------------------ HELPER FUNCTIONS ------------------------------------------
##########  SCRAPING ##########################################
def init_driver(driver_dir, headless=True):
    # Check driver compatibility
    browser_ver = chromedriver_helper.get_chrome_version()
    if browser_ver is None:
        print("Could not retrieve Chrome version. Exiting.")
        return None

    # Get the correct WebDriver
    driver_path = chromedriver_helper.get_webdriver(driver_dir, browser_ver)

    chrome_options = Options()
    if headless:
        chrome_options.add_argument("--headless=new")
    chrome_options.add_argument("--disable-gpu")  
    chrome_options.add_argument("--no-sandbox")  
    chrome_options.add_argument("--disable-dev-shm-usage")  

    service = Service(driver_path)
    driver = webdriver.Chrome(service=service, options=chrome_options)
    driver.maximize_window()
    return driver

def scrape_website(driver, url, dfs, tabs):
    driver.get(url)
    time.sleep(5) # wait for page to load

    # Iterate through each tab, click it, and scrape the table
    for tab_name, tab_id in tabs.items():
        # Click on the tab using its id
        tab_element = driver.find_element(By.ID, tab_id)
        tab_element.click()

        time.sleep(2)
        
        df = scrape_table(driver, tab_name)
        dfs[tab_name] = df

    driver.quit()

def scrape_table(driver, tab_name):
    # Find all tables
    tables = driver.find_elements(By.TAG_NAME, 'table')
    
    for table in tables:
        # Check if the table contains both <thead> and <tbody>
        if table.find_elements(By.TAG_NAME, 'thead') and table.find_elements(By.TAG_NAME, 'tbody'):
            headers = [th.text for th in table.find_elements(By.XPATH, ".//thead//tr//th")]
            rows = table.find_elements(By.XPATH, ".//tbody//tr")

            data = []
            for row in rows:
                cells = [cell.text for cell in row.find_elements(By.TAG_NAME, 'td')]
                if cells:
                    data.append(cells)

            if headers and data:
                df = pd.DataFrame(data, columns=headers)
                # print(f"{tab_name} dataframe created")
                return df
    print(f"No valid table found for {tab_name}")
    return pd.DataFrame()

def count_empty_df(dfs):
    return sum(1 for df in dfs.values() if not df.empty)


########## CSV ##########################################
# Read the csv file 'history.csv' and create a list of existing names
def read_history_csv(file_name):
    if os.path.exists(file_name) and os.stat(file_name).st_size > 0: #file not empty
        # Read the existing CSV into a DataFrame
        history_df = pd.read_csv(file_name, header=None)
        # Flatten all the rows into a single list and remove duplicates
        existing_names = history_df.stack().unique().tolist()
    else:
        # If file doesn't exist, create it (empty history, no names)
        history_df = pd.DataFrame()
        history_df.to_csv(file_name, header=False, index=False)
        existing_names = []
    
    # print(history_df)
    return existing_names, history_df

def update_history_csv(new_names, history_days, file_name):
    # Read existing history data
    existing_names, history_df = read_history_csv(file_name)

    # Determine the required number of columns
    max_columns = max(len(new_names), history_df.shape[1])

    # Pad the DataFrame to have the required number of columns
    if history_df.shape[1] < max_columns:
        history_df = history_df.reindex(columns=range(max_columns))

    # Pad `new_names` to match the required number of columns
    if len(new_names) < max_columns:
        new_names.extend([''] * (max_columns - len(new_names)))

    # Append the new names row to the DataFrame
    history_df.loc[len(history_df)] = new_names

    # Keep only the last 14 rows
    if len(history_df) > history_days:
        history_df = history_df.iloc[-history_days:]

    # Save the updated DataFrame back to the CSV file
    history_df.to_csv(file_name, header=False, index=False)
    # print(f"Updated history written to '{file_name}'.")

def reset_history_csv(file_name="history.csv"):
    with open(file_name, "w") as history_file:
        history_file.write("")  # Create a blank file

def read_excel_row_csv(csv_filename):
    # Check if the file exists
    if not os.path.exists(csv_filename):
        # If the file doesn't exist, create it and write the default value 3
        with open(csv_filename, mode='w', newline='') as file:
            writer = csv.writer(file)
            writer.writerow([3])  # Write 3 as the default row number
        return 3  # Return the default value
    
    # If the file exists, read the row number
    with open(csv_filename, mode='r', newline='') as file:
        reader = csv.reader(file)
        for row in reader:
            return int(row[0])  # Return the number as an integer

def write_excel_row_csv(last_row, csv_filename):
    # Open the CSV file in write mode ('w'), which will overwrite the file
    with open(csv_filename, mode='w', newline='') as file:
        writer = csv.writer(file)
        writer.writerow([last_row])  # Write the row number as a single value in a single row

def check_files_exist(excel, history_csv, excel_row_csv):
    # check if file exists, clone from headers.xlsx if doesnt exist
    if not os.path.exists(excel):
        if os.path.exists(EXCEL_TEMPLATE_PATH):
            # Duplicate the file and rename it
            shutil.copy(EXCEL_TEMPLATE_PATH, excel)
            print(f"File '{excel}' has been created by duplicating '{EXCEL_TEMPLATE_PATH}'.")
            write_excel_row_csv(3, excel_row_csv)
            reset_history_csv(history_csv)   
        else:
            print(f"Source file '{EXCEL_TEMPLATE_PATH}' does not exist. Cannot create '{excel}'.")


##########  PROCESSING ##########################################
# 2. Check the DataFrame of the day against the existing names
def remove_existing_names(dfs_raw, existing_names):
    # Get the names from the 'symbol' column
    curr_names = dfs_raw["overview"]["Symbol"].tolist()
    # print(curr_names)
    
    # Find indices of rows where the 'symbol' is in existing names
    indices = [index for index, name in enumerate(curr_names) if name in existing_names]
    # print(indices)

    if len(indices) == len(curr_names): ## if no new names
        return False

    for key, df in dfs_raw.items():
        dfs_raw[key] = df.drop(indices).reset_index(drop=True)
    
    # print(dfs_raw["overview"])
    return True

def remove_by_volume_and_replace_key(dfs_raw, dfs_filtered, new_keys, threshold=0.7):
    indices = [] # to remove
    # dfs_raw["Volume"] = dfs_raw["Volume"].apply(clean_and_remove_magnitude)
    for index, row in dfs_raw["overview"].iterrows():
        if float(row['Volume']) < threshold:
            indices.append(index)

    count = len(dfs_raw["overview"]) - len(indices)

    if count == 0: # no names above threshold
        return count
    # if len(indices) == len(dfs_raw["overview"]): # if no names above threshold
    #     return False
    for i, (key, df) in enumerate(dfs_raw.items()):
        dfs_filtered[new_keys[i]] = dfs_raw[key].drop(indices).reset_index(drop=True)
    
    return count
    
def filter_all(dfs_raw, dfs_filtered, existing_names, new_keys, vol_threshold=0.7):
    dfs_raw["overview"]["Symbol"] = dfs_raw["overview"]["Symbol"].apply(clean_name)
    dfs_raw["overview"]["Volume"] = dfs_raw["overview"]["Volume"].apply(clean_and_remove_magnitude)
    
    flag = remove_existing_names(dfs_raw, existing_names)
    if flag is False:
        return flag
    flag = remove_by_volume_and_replace_key(dfs_raw, dfs_filtered, new_keys, vol_threshold)
    return flag

def transfer_columns(dfs):
    #transfer last 2 columns of basic (vol, rel vol) into index 3,4 of price
    transfer_data = dfs['basic'].iloc[:, -2:]
    dfs['price'].insert(2, transfer_data.columns[0], transfer_data.iloc[:,0]) #insert(index, column name, column data)
    dfs['price'].insert(3, transfer_data.columns[1], transfer_data.iloc[:,1])
    dfs['basic'] = dfs['basic'].iloc[:, :-2] # remove from original

def add_break_date(dfs):
    date = datetime.now().date()
    # date = datetime.now().strftime("%d %b %Y")  # Format: DD/MM/YYYY
    dfs['basic'].insert(1, "Date Break", date)

def add_ev_market_cap(dfs):
    dfs['valuation'].insert(7, "EV / Market Cap", (dfs['valuation']['EV'].astype(float) / dfs['basic']['Market cap'].astype(float)).round(1))
# MAIN
def clean_all(dfs, columns, non_percentage_columns):
    for i, (old_key, cols) in enumerate(columns.items()):
        key = list(dfs.keys())[i]
        # print(i)
        dfs[key] = dfs[key].iloc[:, cols] # only keep columns specified
        # print(dfs[key].columns)

        #change from unicode to ascii minus sign
        dfs[key] = clean_replace_unicode(dfs[key])

        #clean data and dont transfer fields yet
        match i:
            case 0:
                clean_tab_basic(dfs[key])
            case 1:
                clean_tab_price(dfs[key])
            case 2:
                clean_tab_valuation(dfs[key])
            case 5:
                clean_tab_earnings(dfs[key])
            case 6:
                clean_tab_balance_sheet(dfs[key])
            case 7:
                clean_tab_cash_flow(dfs[key])
            case _:
                if i != 3 and i != 4:
                    print(f"{key} not found, unable to clean")
        
    # additional things like transfer / add column
    transfer_columns(dfs)
    add_break_date(dfs)
    add_ev_market_cap(dfs)

    # change all numbers to float
    for i, (key, df) in enumerate(dfs.items()):
        clean_number_format(df, i)


##########  GENERIC CLEAN FUNCTIONS ##########################################
# for magnitude after number = 80.4 K SGD, return str
def clean_and_remove_magnitude(data):
    parts = data.split() # split by white space
    if (len(data) > 1):
        if (len(parts) > 1): # if ends with K,M,B
            number, magnitude = parts[0], parts[1]
            # if number[0] == '\u2212':
            #     number = number.replace('\u2212', '\u002D')

            if magnitude == 'K':
                return f"{float(number) / 1000:.4f}"
            elif magnitude == 'M':
                return number
            elif magnitude == 'B':
                return str(float(number) * 1000)
            else:
                return data
        else:
            return f"{float(data) / 1000000:.4f}"
    else:
        return data

# for currency after number = 25 SGD, return str
def clean_and_remove_currency(data):
    if len(data) > 1:
        parts = data.split()
        return parts[0]
    else:
        return data

# keep only the name between the last two \n = D05\nDBS\nD
def clean_name(data):
    parts = data.split('\n')
    return parts[-2]

def clean_replace_unicode(df):
    df = df.map(lambda cell: cell.replace('\u2014', '\u002D') if cell.startswith('\u2014') else cell) # unicode dash
    df = df.map(lambda cell: cell.replace('\u2212', '\u002D') if cell.startswith('\u2212') else cell) # unicode minus
    return df

# def clean_number_format(df, i, non_percentage_columns):
#     if i == 0:  # basic tab
#         df.iloc[:, 3] = df.iloc[:, 3].astype(float)
#     else:
#         for col_index, column in enumerate(df.columns):
#             # Check if column is in non_percentage_columns for this dataframe
#             if non_percentage_columns[i] == -2 or col_index in non_percentage_columns[i]:
#                 # Non-percentage column, convert directly to float unless it has "-"
#                 df[column] = df[column].apply(lambda x: float(x) if isinstance(x, str) and x != "-" else x)
#             elif non_percentage_columns[i] == -1 or col_index not in non_percentage_columns[i]:
#                 # Percentage column, handle sign, commas, and "%"
#                 df[column] = df[column].apply(
#                     lambda x: (
#                         float(x.lstrip('+-').replace(',', '').replace('%', '')) / 100 * (-1 if x.startswith('-') else 1)
#                         if isinstance(x, str) and x.endswith('%') and x != "-" else
#                         x  # Keep "-" or any non-percentage value unchanged
#                     )
#                 )

#     return df

def clean_number_format(df, i):
    if i == 0:  # basic tab
        df.iloc[:, 3] = df.iloc[:, 3].astype(float)
    else:
        for col_index, column in enumerate(df.columns):
            # Process each cell to determine its type
            df[column] = df[column].apply(
                lambda x: (
                    float(x.lstrip('+-').replace(',', '').replace('%', '')) / 100 * (-1 if x.startswith('-') else 1)
                    if isinstance(x, str) and x.endswith('%') else
                    float(x) if isinstance(x, str) and x != "-" else
                    x  # Leave "-" or invalid values unchanged
                )
            )

    return df


##########  CLEAN INDIV TABS  ##########################################
def clean_tab_basic(df):
    # name, (date of break)(+), sector, market cap, (vol, rel vol)(-)
    # df['Symbol'] = df['Symbol'].apply(clean_name)
    df['Market cap'] = df['Market cap'].apply(clean_and_remove_magnitude)

def clean_tab_price(df):
    # name, price, price % change, (vol, rel vol)(+), all performance columns
    df['Price'] = df['Price'].apply(clean_and_remove_currency)

def clean_tab_valuation(df):
    df['EV'] = df['EV'].apply(clean_and_remove_magnitude)

def clean_tab_earnings(df):
    df['Revenue\nTTM'] = df['Revenue\nTTM'].apply(clean_and_remove_magnitude)
    df['Gross profit\nTTM'] = df['Gross profit\nTTM'].apply(clean_and_remove_magnitude)
    df['Net income\nTTM'] = df['Net income\nTTM'].apply(clean_and_remove_magnitude)
    df['EBITDA\nTTM'] = df['EBITDA\nTTM'].apply(clean_and_remove_magnitude)

def clean_tab_balance_sheet(df):
    df['Cash on hand\nFQ'] = df['Cash on hand\nFQ'].apply(clean_and_remove_magnitude)
    df['Net debt\nFQ'] = df['Net debt\nFQ'].apply(clean_and_remove_magnitude)
    df['Total equity\nFQ'] = df['Total equity\nFQ'].apply(clean_and_remove_magnitude)

def clean_tab_cash_flow(df):
    df['Operating CF\nTTM'] = df['Operating CF\nTTM'].apply(clean_and_remove_magnitude)
    df['FCF\nTTM'] = df['FCF\nTTM'].apply(clean_and_remove_magnitude)


##########  EXCEL  ##########################################
def write_excel(dfs, filepath, last_row, excel_keys, non_percentage_columns):
    # Load the workbook and select the active sheet
    workbook = load_workbook(filepath)
    sheet = workbook.active
    prev_df_len = 0
    start_col = 1 # index 1 is first column

    #formatting
    percentage_format = '+0.0% ;[Red]-0.0%'  # Removed the plus sign and simplified
    non_percentage_format = '#,##0.00 ;[Red]-#,##0.00'
    beige_fill = PatternFill(start_color="F8CBAD", end_color="F8CBAD", fill_type="solid")

    # Iterate over each DataFrame in the dictionary
    for i, _ in enumerate(dfs):
        start_row = last_row + 1
        start_col = start_col + prev_df_len
        df = dfs[excel_keys[i]] # use excel keys order
        for j, row in df.iterrows(): # loop row within 1 df
            for k, (col_name, value) in enumerate(row.items()): # loop column within 1 row
                cell = sheet.cell(row=start_row + j, column=start_col + k, value=value)

                # apply custom date style
                if col_name == "Date Break":
                    cell.number_format = "DD MMM YYYY" # apply date format
                    cell.fill = beige_fill

                # Apply formatting based on value type
                if isinstance(value, float):
                    # Handle non-percentage vs percentage formatting
                    if isinstance(non_percentage_columns[i], int):
                        # If -2, all columns are non-percentage
                        if non_percentage_columns[i] == -2:
                            cell.number_format = non_percentage_format
                        elif non_percentage_columns[i] == -1:
                            cell.number_format = percentage_format
                    elif isinstance(non_percentage_columns[i], list):
                        # If a list, check if column index is in the list
                        if k in non_percentage_columns[i]:
                            cell.number_format = non_percentage_format
                        else:
                            cell.number_format = percentage_format

                # apply red text color for negative percentages
                # if isinstance(value, str):
                #     if len(value) > 1:
                #         if value.startswith('-'):
                #             cell.font = Font(color="FF0000")  # Red color for negative values
                        
                    # if value[0] == '\u002D' or value[0] == '\u2212': # ascii or unicode minus symbol
                    #     if len(value) > 1:
                    #         cell.font = Font(color="FF0000")  # Red color for negative values
        prev_df_len = len(df.columns)

    # Save workbook
    workbook.save(filepath)
    # print("Excel saved successfully")


##########  LOGGING  ##########################################
def write_crash_logs():
    log_filename = os.path.join(LOGS_DIR, f"CrashLogs{datetime.now().strftime('%d%m%Y')}.txt")
    logging.basicConfig(filename=log_filename, 
                            level=logging.INFO, 
                            format='%(asctime)s - %(levelname)s - %(message)s')

    logging.error(f"Error: {e}")
    logging.error(traceback.format_exc())
    logging.info("Exiting program")





#------------------------------------------ MAIN ------------------------------------------
if __name__ == "__main__":

    dfs_raw = {}
    dfs_filtered = {}

    try:
        ############### WEB SCRAPING ###############
        driver = init_driver(CHROMEDRIVER_DIR)
        
        print (f"Scraping {URL} ...")

        scrape_website(driver, URL, dfs_raw, TABS)
        print(f"Website scraped with {count_empty_df(dfs_raw)} tabs")

        ############### PROCESSING ###############
        check_files_exist(EXCEL_PATH, HISTORY_CSV_PATH, EXCEL_ROW_CSV_PATH)

        print(f"Calculating based on past {HISTORY_DAYS} days ...")
        
        existing_names, history_df = read_history_csv(HISTORY_CSV_PATH)
        have_new_names = filter_all(dfs_raw, dfs_filtered, existing_names, NEW_KEYS, VOL_THRESHOLD)
        print(f"There are {have_new_names} new names today exceeding {VOL_THRESHOLD} Mn")

        if have_new_names > 0:
            print(f"Processing data ...")
            clean_all(dfs_filtered, KEEP_COLUMNS, NON_PERCENTAGE_COLUMNS)
            # print(dfs_filtered["basic"])

            last_row = read_excel_row_csv(EXCEL_ROW_CSV_PATH) # last line of current excel
            write_excel(dfs_filtered, EXCEL_PATH, last_row, EXCEL_KEYS_ORDER, NON_PERCENTAGE_COLUMNS)
            print(f"{EXCEL_PATH} updated successfully")

            # update excel_row.csv and history.csv
            last_row = last_row + len(dfs_filtered["basic"])
            write_excel_row_csv(last_row, EXCEL_ROW_CSV_PATH)
            new_names = dfs_filtered["basic"]["Symbol"].tolist()
        else:
            new_names = [''] * history_df.shape[1]

        # print(new_names)
        update_history_csv(new_names, HISTORY_DAYS, HISTORY_CSV_PATH)
        print("Helper files updated successfully")

    except Exception as e:
        print(f"Error: {e}")
        
        write_crash_logs()
        print(f"Crash Logs written to {LOGS_DIR}, exiting program...")
    
    finally:
        if 'driver' in locals():
            driver.quit()