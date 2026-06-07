'''
Helper function to generate earnings charts

TODO:
    - If no earnings chart, find other sources (TradingView)
    - Add Op Earnings in chart

'''

import re
import math
import pandas as pd
import kaleido
import plotly
import plotly.graph_objs as go
from plotly.subplots import make_subplots
from datetime import datetime

def func(x):
    if '(' in x:
        denom = re.sub(r'[^a-zA-Z]', '' ,x)
        if denom == 'T':
            num = re.sub('[^0-9.]','',x)
            num = pd.to_numeric(num) * -1
            num = num * 1000000000000
            return num
        elif denom == 'B':
            num = re.sub('[^0-9.]','',x)
            num = pd.to_numeric(num) * -1
            num = num * 1000000000
            return num
        elif denom == 'M':
            num = re.sub('[^0-9.]','',x)
            num = pd.to_numeric(num) * -1
            num = num * 1000000
            return num
        elif denom == 'K':
            num = re.sub('[^0-9.]','',x)
            num = pd.to_numeric(num) * -1
            num = num * 1000
            return num
    elif 'T' in x:
        num = re.sub('[^0-9.]','',x)
        num = pd.to_numeric(num)
        num = num * 1000000000000
        return num   
    elif 'B' in x:
        num = re.sub('[^0-9.]','',x)
        num = pd.to_numeric(num)
        num = num * 1000000000
        return num   
    elif 'M' in x:
        num = re.sub('[^0-9.]','',x)
        num = pd.to_numeric(num)
        num = num * 1000000
        return num
    elif 'K' in x:
        num = re.sub('[^0-9.]','',x)
        num = pd.to_numeric(num)
        num = num * 1000
        return num
    else:
        return x

def get_earnings(ticker_dict):
    print("\n-------------- Scraping Earnings from MarketWatch -------------- \n")

    periods =['A', 'Q']
    for ticker in ticker_dict:
        stock = ticker.split('.')[0]
        suffix = ticker.split('.')[1]
        
        # Define country code for scraping marketwatch based on Yahoo finance suffix
        if suffix == 'SI':
            market = 'sg'
        elif suffix == 'BK':
            market = 'th'
        elif suffix == 'HK':
            stock = stock.strip("0")
            market = 'hk'
        elif suffix == 'KS' or suffix == 'KQ':
            market = 'kr'
        elif suffix == 'AX':
            market = 'au'
        elif suffix == 'T':
            market = 'jp'
            
        for period in periods:
            if period == 'A':
                url = f'https://www.marketwatch.com/investing/stock/{stock}/financials/income?countrycode={market}'
            elif period == 'Q':
                url = f'https://www.marketwatch.com/investing/stock/{stock}/financials/income/quarter?countrycode={market}'
            try:
                df = pd.read_html(url)[4]
                df.columns.values[0] = 'Item'
                df = df.iloc[:,:-1]  
                df = df.fillna('-')
                df = df.applymap(func)    
                df.to_csv(f'earnings/data/{ticker}_{period}.csv')
                print(f'{ticker}: {period} Earnings saved')
            except Exception as e:
                print(f"Could not scrape earnings for {ticker} {period} due to: {e}")
                continue

    generate_earnings_chart(ticker_dict)

def create_suffix(n):
    suffix = ['', 'K', 'M', 'B', 'T']
    try:
        n = float(n)
        suffixID = max(0,min(len(suffix)-1,
                            int(math.floor(0 if n == 0 else math.log10(abs(n))/3))))
        return '{:.2f}{}'.format(n / 10**(3 * suffixID), suffix[suffixID])
    except:
        return '-'


def generate_earnings_chart(ticker_dict):
    print("\n-------------- Saving Earnings Charts -------------- \n")

    for ticker in ticker_dict:
        name = ticker_dict[ticker]
        try:
            #Annual rev
            data = pd.read_csv(f'earnings/data/{ticker}_A.csv')
            revenue = data.iloc[0]
            Rev_A = revenue.values.tolist()[2:]
            Rev_A = [float(x) if x != '-' else '-' for x in Rev_A]
            Labels_Rev_A = list(map(create_suffix, Rev_A))
            Dates_A = revenue.index.tolist()[2:]
                
            #Annual NP
            row = data.loc[data['Item'] == 'Net Income  Net Income'].index.tolist()[0]
            Inc = data.iloc[row]
            Inc_A = Inc.values.tolist()[2:]
            Inc_A = [float(x) if x != '-' else '-' for x in Inc_A]
            Labels_Inc_A = list(map(create_suffix, Inc_A))
            
            #Periodic rev
            data = pd.read_csv(f'earnings/data/{ticker}_Q.csv')
            revenue = data.iloc[0]
            Rev_P = revenue.values.tolist()[2:]
            Rev_P = [float(x) if x != '-' else '-' for x in Rev_P]
            Labels_Rev_P = list(map(create_suffix, Rev_P))
            Dates_P = revenue.index.tolist()[2:]
            Dates_P = [datetime.strptime(x, '%d-%b-%Y').strftime('%b-%y') if len(x) >= 8 and int(x[-4:]) >= 1900 else 'N/A' for x in Dates_P]

            #Periodic NP
            row = data.loc[data['Item'] == 'Net Income  Net Income'].index.tolist()[0]
            Inc = data.iloc[row]
            Inc_P = Inc.values.tolist()[2:]
            Inc_P = [float(x) if x != '-' else '-' for x in Inc_P]
            Labels_Inc_P = list(map(create_suffix, Inc_P))
            
        except Exception as e:
            print(f"{ticker}'s earnings chart NOT generated due to: {e}")
            continue
        
        # Change ticker to without suffix for easier reference in email
        symbol = ticker.split('.')[0]

        fig = go.Figure()
        fig = plotly.subplots.make_subplots(rows=2, cols=2, shared_xaxes=False, shared_yaxes=False)  #, column_widths=(0.5,0.5))#, vertical_spacing=0.2)#, row_heights=[0.5,0.5])

        fig.add_trace(go.Bar(x = Dates_A, 
                             y = Rev_A,
                             name = "Yearly Rev",
                             marker_color = "#557B83",
                             text = Labels_Rev_A,
                             textposition = "outside",
                             cliponaxis = False
                            ), row=1, col=1)

        fig.add_trace(go.Bar(x = Dates_A, 
                             y = Inc_A,
                             name="Yearly NP",
                             marker_color="#39AEA9",
                             text = Labels_Inc_A,
                             textposition= "outside",
                             cliponaxis=False
                            ), row=2, col=1)

        fig.add_trace(go.Bar(x = Dates_P, 
                              y = Rev_P,
                              name = "Periodic Rev",
                              marker_color = "#94B49F",
                              text = Labels_Rev_P,
                              textposition = "outside",
                              cliponaxis = False
                            ), row=1, col=2)

        fig.add_trace(go.Bar(x = Dates_P, 
                              y = Inc_P,
                              name="Periodic NP",
                              marker_color = "#CEE5D0",
                              text = Labels_Inc_P,
                              textposition = "outside",
                              cliponaxis = False
                            ), row=2, col=2)

        fig.update_layout(
            paper_bgcolor="#FFFFFF", ## background of the plot
            plot_bgcolor="#FFFFFF",
            autosize=True,
            width=900,
        
            title={ 'text': '<b>{} - {}</b>'.format(symbol, name), 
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
        print(f'Saved earnings chart of {ticker}')
    
