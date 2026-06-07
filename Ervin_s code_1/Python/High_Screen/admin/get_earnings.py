'''
Scrape earnings data from tradingview

TODO:
    - Get gross/ operating earnings too
'''

import re
import time 
import pandas as pd
import plotly
import plotly.graph_objs as go
from plotly.subplots import make_subplots
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

import unicodedata


def get_df(content):
    periods = []
    values = []
    changes = []
    change_percentages = []
    for x in content:
        items = x.find_all('div', class_=re.compile(r'\bitem\b'))
        for item in items:
            child_divs = item.find_all('div')
            periods.append(child_divs[0].text)
            values.append(child_divs[1].text)
            changes.append(child_divs[2].text)
            change_percentages.append(child_divs[3].text)
    
    # Checks if there are values are retrieved from scrape
    period_check = [x for x in periods if x != 'Period'] 
    all_dash = all(x == '-' for x in period_check)   
    
    if all_dash:
        df = pd.DataFrame()
        
    else:
        data = {'Period': periods,
                'Value': values,
                'Change': changes,
                'Change %': change_percentages}
        
        df = pd.DataFrame(data)
    
    return df

# #Test individual stock
# market = 'HKEX'
# ticker = '8168'
# stock = '8168.HK'

# Function to get extract earnings from TradingView
def get_earnings_TV(stock_dict):
    try:
        suffix = next(iter(stock_dict.keys())).split('.')[1]
    except:
        suffix = 'US'
        
    # Assign markets for url
    if suffix == 'T':
        market = 'TSE-'
    elif suffix == 'AX':
        market = 'ASX-'
    elif suffix == 'HK':
        market = 'HKEX-'
        stock_dict = {key.lstrip('0'): value for key, value in stock_dict.items()}
    elif suffix == 'US':
        market = ''
    
    # Initiate chrome through selenium
    chrome_options = Options()
    chrome_options.add_argument("--headless")
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=chrome_options)
    driver.implicitly_wait(5)
    
    data_types = ['total-revenue', 'net-income']
    
    # Create a blank dictionary to store earnings data
    earnings_data = {}

    for stock in stock_dict:
        print(f"Getting data for {stock} \n")
        
        ticker = stock.split('.')[0]      
        
        # Create a key in the dictionary for each stock
        earnings_data[stock] = {}

        for data_type in data_types:
            sleep_timer = 0.5

            url = f'https://www.tradingview.com/symbols/{market}{ticker}/financials-income-statement/{data_type}/'
            driver.get(url)
            time.sleep(sleep_timer) # Extra waiting time to load
            
            # Read page html
            soup = BeautifulSoup(driver.page_source, "html.parser")
            content = soup.select('div[class*="table-CbBHHTvu"]')
            
            # Get dataframe of rev/NP
            df = get_df(content)
            
            # Reload page if initial scrape wsa blank
            reload_attempts = 0
            while df.empty and reload_attempts < 5:
                sleep_timer += 0.5
                reload_attempts += 1
        
                # Reload the page and wait longer
                print("Reloading page...")
                print(f"Sleep timer: {sleep_timer}")
                driver.get(url)
                time.sleep(sleep_timer)  # Wait for a longer time to load
                
                # Update the soup object
                soup = BeautifulSoup(driver.page_source, "html.parser")
                content = soup.select('div[class*="table-CbBHHTvu"]')
                df = get_df(content)
            
            if df.empty:
                print(f"Could not get {data_type} data for {stock}")
                continue
            
            # Split into annual/ periodic 
            split_index = df.index[df['Period'] == 'Period'].tolist()
            # Get annual data
            df1 = df.iloc[split_index[0]+1:split_index[1]-1]
            # Populate dictionary
            key = 'Rev_A' if data_type == 'total-revenue' else 'Inc_A'
            earnings_data[stock][key] = df1
            
            # Get periodic data
            df2 = df.iloc[split_index[1]+1:]
            #Populate dictionary
            key = 'Rev_P' if data_type == 'total-revenue' else 'Inc_P'
            earnings_data[stock][key] = df2
               
    driver.quit()
    return earnings_data

# earnings_data = get_earnings_TV(stocks)


def convert_non_printable(values):
    converted_values = []

    for value in values:
        printable_value = ''.join(c for c in value if unicodedata.category(c)[0] != 'C')
        converted_values.append(printable_value.replace('−', '-'))

    return converted_values


def convert_values_to_float(values):
    scale_multipliers = {'B': 1e9, 'M': 1e6, 'K': 1e3, 'T': 1e12}
    converted_values = []

    for value in values:
        try:
            suffix = value[-1]
            sign = -1 if value[0] == '-' else 1  # Note that − is different from -
            numeric = re.search(r'([\d.]+)', value).group()
            converted_value = float(numeric) * scale_multipliers.get(suffix, 1) * sign
            converted_values.append(converted_value)
        except:
            converted_values.append(value)

    return converted_values


def convert_percentages_to_float(percentages):
    converted_percentages = []

    for percentage in percentages:
        try:
            numeric = re.search(r'([\d.]+)', percentage).group()
            sign = 1 if '+' in percentage else -1
            converted_percentage = float(numeric) * sign
            converted_percentages.append(converted_percentage)
        except:
            converted_percentages.append(0)

    return converted_percentages


# TODO: Change all '-' to " "
def gen_earnings_chart(earnings_data, stock_dict):
    # Get suffix for below assignment of market
    try:
        suffix = next(iter(stock_dict.keys())).split('.')[1]
    except:
        suffix = 'US'
        
    # Assign markets for url
    if suffix == 'HK':
        stock_dict = {key.lstrip('0'): value for key, value in stock_dict.items()}
    
    labels = {'Rev_A': {'row':1, 'col':1, 'name':'Yearly Rev', 'bar_color':'#557B83', 'line_color': '#244147'}, 
              'Rev_P': {'row':1, 'col':2, 'name':'Periodic Rev', 'bar_color':'#94B49F', 'line_color': '#3c674b'},
              'Inc_A': {'row':2, 'col':1, 'name':'Yearly NP', 'bar_color':'#39AEA9', 'line_color': '#0d6561'},
              'Inc_P': {'row':2, 'col':2, 'name':'Periodic NP', 'bar_color':'#CEE5D0', 'line_color': '#3a9e43'}}
    
    for stock in earnings_data:
        stock_name = stock_dict[stock]
        ticker = f"{stock.split('.')[0].zfill(4)}.{suffix}" if suffix == 'HK' else stock
            
        try:
            # Create instance of plotly figure
            fig = go.Figure()
            fig = plotly.subplots.make_subplots(rows=2, cols=2, shared_xaxes=False, shared_yaxes=False, specs=[[{"secondary_y": True}, {"secondary_y": True}], [{"secondary_y": True}, {"secondary_y": True}]])  #, column_widths=(0.5,0.5))#, vertical_spacing=0.2)#, row_heights=[0.5,0.5])
    
            for label in labels:
                df = earnings_data[stock][label]
                row = labels[label]['row']
                col = labels[label]['col']
                name = labels[label]['name']
                bar_color = labels[label]['bar_color'] 
                line_color = labels[label]['line_color'] 

                pct_chg_labels = df['Change %'].tolist()[::-1]
                # test = convert_non_printable(pct_chg_labels) #Convert to printable values

                pct_chg_data = convert_percentages_to_float(pct_chg_labels)
                value_labels = df['Value'].tolist()[::-1] # [::-1] reverses the order of the list
                values_printable = convert_non_printable(value_labels) #Convert to printable values
                data = convert_values_to_float(values_printable)
                dates = df['Period'].tolist()[::-1] 
                
                fig.add_trace(go.Bar(x = dates, 
                                     y = data,
                                     name = name,
                                     marker_color = bar_color,
                                     text = value_labels,
                                     textposition = "outside",
                                     cliponaxis = False
                                    ), row=row, col=col)
            
                fig.add_trace(go.Scatter(x = dates, 
                                     y = pct_chg_data,
                                     marker_color = line_color,
                                     cliponaxis = False,
                                     showlegend=False
                                    ), row=row, col=col, secondary_y=True)
            
            fig.update_layout(
                paper_bgcolor="#FFFFFF", ## background of the plot
                plot_bgcolor="#FFFFFF",
                autosize=True,
                width=1000,
            
                title={ 'text': '<b>{} - {}</b>'.format(stock, stock_name), 
                        'y': 0.90,
                        'x': 0.5,
                        'xanchor': 'center',
                        'yanchor': 'top'},
                titlefont=dict(
                    size=16,
                    color="black"),
    
                template="simple_white",
                
                font=dict(
                    family="Courier New, monospace",
                    size=12,
                    color="black")
            )
            
            # fig.show()
            fig.write_image(f'earnings/charts/{ticker}_fin.png', engine='kaleido')
            print(f'Saved earnings chart of {stock}')
            
        except Exception as e:
            print(f"{stock}'s earnings chart was not saved due to {e}")
            continue
        
# gen_earnings_chart(earnings_data, stock_dict)  

#%%

# def gen_earnings_chart_test(earnings_data, stock_dict):
#     labels = {'Rev_A': {'row':1, 'col':1, 'name':'Yearly Rev', 'color':'#557B83'}, 
#               'Rev_P': {'row':1, 'col':2, 'name':'Periodic Rev', 'color':'#94B49F'}, 
#               'Inc_A': {'row':2, 'col':1, 'name':'Yearly NP', 'color':'#39AEA9'},
#               'Inc_P': {'row':2, 'col':2, 'name':'Periodic NP', 'color':'#CEE5D0'}}
   
#     for stock in earnings_data:
#         try:
#             stock_name = stock_dict[stock]
            
#             # Create instance of plotly figure
#             fig = go.Figure()
#             fig = plotly.subplots.make_subplots(rows=2, cols=2, shared_xaxes=False, shared_yaxes=False)  #, column_widths=(0.5,0.5))#, vertical_spacing=0.2)#, row_heights=[0.5,0.5])
    
#             for label in labels:
#                 df = earnings_data[stock][label]
#                 row = labels[label]['row']
#                 col = labels[label]['col']
#                 name = labels[label]['name']
#                 color = labels[label]['color'] 
                
#                 value_labels = df['Value'].tolist()[::-1] # [::-1] reverses the order of the list
#                 data = convert_values_to_float(value_labels)
#                 dates = df['Period'].tolist()[::-1] 
                
#                 fig.add_trace(go.Bar(x = dates, 
#                                      y = data,
#                                      name = name,
#                                      marker_color = color,
#                                      text = value_labels,
#                                      textposition = "outside",
#                                      cliponaxis = False
#                                     ), row=row, col=col)
            
#             fig.update_layout(
#                 paper_bgcolor="#FFFFFF", ## background of the plot
#                 plot_bgcolor="#FFFFFF",
#                 autosize=True,
#                 width=1000,
            
#                 title={ 'text': '<b>{} - {}</b>'.format(stock, stock_name), 
#                         'y': 0.90,
#                         'x': 0.5,
#                         'xanchor': 'center',
#                         'yanchor': 'top'},
#                 titlefont=dict(
#                     size=16,
#                     color="black"),
    
#                 template="simple_white",
                
#                 font=dict(
#                     family="Courier New, monospace",
#                     size=12,
#                     color="black")
#             )
            
#             fig.write_image(f'earnings/charts/{stock}_fin.png', engine='kaleido')
#             print(f'Saved earnings chart of {stock}')
            
#         except Exception as e:
#             print(f"{stock}'s earnings chart was not saved due to {str(e)}")

#%% FUNCTION TO CHOOSE COLOUR OF LINE CHART WRT BAR CHART

# import colorsys

# def adjust_color(color, brightness_factor, saturation_factor):
#     # Convert color from HEX to RGB
#     r, g, b = int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)
    
#     # Convert RGB to HLS
#     h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    
#     # Adjust brightness and saturation
#     l *= brightness_factor
#     s *= saturation_factor
    
#     # Convert HLS to RGB
#     r, g, b = colorsys.hls_to_rgb(h, l, s)
    
#     # Convert RGB to HEX
#     hex_color = "#{:02x}{:02x}{:02x}".format(int(r * 255), int(g * 255), int(b * 255))
    
#     return hex_color    
 
# 'bar_color':'#557B83', 'line_color': '#244147'}, 
# 'bar_color':'#94B49F', 'line_color': '#3c674b'},
# 'bar_color':'#39AEA9', 'line_color': '#0d6561'},
# 'bar_color':'#CEE5D0', 'line_color': '#3a9e43'}}
# bar_color = "#557B83"
# line_color = adjust_color(bar_color, brightness_factor=0.5, saturation_factor=1.5)
# prin
## Get periodicity of datat(line_color)
#%% OTHER CODE

# titles = soup.select('div[class*="title-uZASQfKW"]')
# for x in titles:
#     print(x.text)

## ERROR HANDLING
# from selenium.webdriver.support.ui import WebDriverWait
# from selenium.webdriver.support import expected_conditions as EC
# from selenium.webdriver.common.by import By
 # wait = WebDriverWait(driver, 10)
 # expected_count = 10  # Adjust the expected count according to your needs
 # wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, 'div[class*="item-CbBHHTvu"]')))
 # wait.until(lambda driver: len(driver.find_elements(By.CSS_SELECTOR, 'div[class*="item-CbBHHTvu"]')) >= expected_count)