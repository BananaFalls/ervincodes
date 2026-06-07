'''
- ASYNC 
- ABOVE 3M HIGH
'''
import os
import datetime as dt
import pandas as pd
import yfinance as yf

os.chdir('C:\\Users\\' + os.getlogin() + '\\OneDrive\\Ervin\\Python\\Signals_DB')
from TelegramBot import sendAlert, sendErrorNotif
from admin.generate_chart_yfin import generate_chart_yfin
from admin.mail import mail, email_error

#TODO: Compile CSVs together

def to_percent(x):
    return f"{x*100:.2f}%"

def top_gainers():
    today_date = dt.datetime.now().strftime("%Y-%m-%d")
    body = "<b>Please find the following top gainers for " + today_date + ":</b><br><br>" 
    markets = {'TH': 'thailand', 'SG': 'singapore'}

    final_tickers = []
    final_names = []
    
    for market in markets:

        # Required fields
        tickers_list = []
        yfin_tickers_list = []
        names_list = []
        pct_chg_list = []
        above_sma_200 = []

        try:
            df = pd.read_csv(f'daily_csv/{today_date}_{markets[market]}-movers-gainers.csv')
            # unwanted_tickers = ['COM7', 'C29', 'TICKER2']
            # df = df[~df['Ticker'].isin(unwanted_tickers)]
        except Exception as e:
            print(f"Couldn't process Top Gainers for {market} due to {e}")
            continue
        
        stock_dict = {list(df.Symbol)[i]: list(df.Name)[i] for i in range(len(list(df.Symbol)))}

        if market == 'SG':
            suffix = '.SI'
        elif market == 'TH':
            suffix = '.BK'
  
        for stock in stock_dict.copy():
            name = stock_dict[stock]
            ticker = stock + suffix

            data = yf.download(tickers=ticker, period='2Y', progress=False)
            last_date = pd.to_datetime(data.index[-1]).strftime("%Y-%m-%d")

            # Check if last entry is today
            if last_date != today_date:
                del stock_dict[stock]
                print(f"Last date for {stock} is not today")
                continue
            
            price = data['Close'].iloc[-1]
            volume = data['Volume'].iloc[-1]
            data["pct_chg"] = data["Close"].pct_change()
            pct_chg = data.loc[today_date]["pct_chg"] 
            sma_200 = data['Close'][-200:].mean()
            if price > sma_200:
                sma_200_decider = True
            else:
                sma_200_decider = False
            
            if market == 'SG':
                if price < 0.1 or volume < 500000:
                    del stock_dict[stock]
                else:
                    tickers_list.append(stock)
                    yfin_tickers_list.append(ticker)
                    names_list.append(name)                    
                    pct_chg_list.append(pct_chg)
                    above_sma_200.append(sma_200_decider)
                
            elif market == 'TH':
                if (price < 5 and volume < 3000000) or (price >= 5 and volume < 1000000):
                    del stock_dict[stock]
                else:
                    tickers_list.append(stock)
                    yfin_tickers_list.append(ticker)
                    names_list.append(name)
                    pct_chg_list.append(pct_chg)
                    above_sma_200.append(sma_200_decider)

        df = pd.DataFrame({"Tickers": tickers_list, "Yfin Tickers": yfin_tickers_list, "Names": names_list, "Pct Chg": pct_chg_list, "Above SMA": above_sma_200}) 
        df['Pct Chg'] = df['Pct Chg'].apply(to_percent)
        
        # Split the dataframe into two dataframes based on the values in the "Above SMA" column
        df_above_sma = df.loc[df['Above SMA'] == True].sort_values(by='Pct Chg', ascending=False)
        df_below_sma = df.loc[df['Above SMA'] == False].sort_values(by='Pct Chg', ascending=False)
        print(df_above_sma)
        print(df_below_sma)

        #Get final list to be passed to generate charts
        df_above_sma.apply(lambda row: final_tickers.extend([row['Yfin Tickers']]), axis=1)
        df_above_sma.apply(lambda row: final_names.extend([row['Names']]), axis=1)

        df_below_sma.apply(lambda row: final_tickers.extend([row['Yfin Tickers']]), axis=1)
        df_below_sma.apply(lambda row: final_names.extend([row['Names']]), axis=1)

        # Email details
        above_sma_email = [a + ' - ' + b + ' [' + c + ']' for a, b, c in zip(df_above_sma['Tickers'], df_above_sma['Names'], df_above_sma['Pct Chg'])]
        body = body + "<b>" + market + "</b><br>" + "<u>Above 200 DMA</u><br>" + "<br>".join(above_sma_email) + "<br><br>"
        below_sma_email = [a + ' - ' + b + ' [' + c + ']' for a, b, c in zip(df_below_sma['Tickers'], df_below_sma['Names'], df_below_sma['Pct Chg'])]
        body = body + "<u>Below 200 DMA</u><br>" + "<br>".join(below_sma_email) + "<br><br>"        

        print(final_tickers)
        print(final_names)
    
    return final_tickers, final_names, body

if __name__ == "__main__":
    os.chdir('C:\\Users\\' + os.getlogin() + '\\OneDrive\\Ervin\\Python\\Signals_DB')
    print("======= Processing Top Gainers for Today =======")

    try:    
        sendAlert('<b>Daily Top Gainers initiated...</b>')
        
        tickers, names, body = top_gainers()
        email_date = dt.datetime.now().strftime("%d %b")
        mail_to = 'ervin.lzh@gmail.com'#; ldy@oasisasiacapital.com; kh@oasisasiacapital.com'
        subject = f'[Top Gainers] - {email_date}'

        print(f"There are {len(tickers)} names on the top gainers list today:")
        
        ticker_dict = {tickers[i]: names[i] for i in range(len(tickers))}

        total_tickers = len(ticker_dict)
        count = 0
        for ticker in ticker_dict:
            count += 1
            print(f"{total_tickers - count} tickers left")

            name = ticker_dict[ticker]
            try:
                generate_chart_yfin(ticker, name)
            except:
                continue
        
        tickers = [ticker.split('.')[0] for ticker in tickers]
        
        # If there are new tickers
        if tickers:
            mail(tickers, mail_to, subject, body)
        else:
            print("No email was sent because there are no new tickers")

        print("======= Completed Top Gainers screen for today =======")
    
    except Exception as e:
        sendErrorNotif('Daily Top Gainers', str(e))
        email_error('Top Gainers', e)
