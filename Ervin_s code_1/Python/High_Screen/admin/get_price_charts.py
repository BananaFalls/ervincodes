'''
Generate and save price charts into price_charts folder using yahoo finance data
'''

import yfinance as yf
import mplfinance as mplf
import matplotlib.pyplot as plt
from pandas_datareader import data as pdr
from datetime import timedelta, datetime

def get_price_chart(ticker, name):
    print(f"\n== Processing price chart for {ticker} ") 

    start_date = datetime.today() - timedelta(days=1825)
    stock = ticker.split('.')[0]

    yf.pdr_override()    
    df = pdr.get_data_yahoo(ticker, start=start_date, progress=False)
    
    try:
        max_px = df['High'].max()
        df['Volume'] = df['Volume']/1000000
        last_vol = round(df['Volume'].iloc[-1], 2)
        df['Vol_MA20'] = df['Volume'].rolling(window=20).mean()
        df['Vol_hline'] = last_vol
        last_px = round(df['Close'].iloc[-1], 2)
        pct_chg = round((((df['Close'].iloc[-1] / df['Close'].iloc[-2]) - 1) * 100), 2)
        wtmd=dict(warn_too_much_data=len(df)+1)
    except Exception as e:
        print(f"== Unable to process chart for {ticker} due to {e}")
    
    my_style = mplf.make_mpf_style(base_mpf_style='charles', mavcolors=['y', 'g', 'r'], edgecolor='black')
    apd = [mplf.make_addplot(df['Vol_MA20'], type = 'line', panel=1,color='y'),
            mplf.make_addplot(df['Vol_hline'], linestyle='-.', linewidths = (0.7), panel=1)]
    config =dict(style = my_style,
                    title = f'{stock} - {name}',
                    ylabel ='Price ($)',
                    mav = (50,100,200),
                    hlines = dict(hlines = last_px, linestyle='-.', linewidths = (1)),
                    volume = True,
                    addplot = apd,
                    figratio = (11,5), #(12,5)
                    ylabel_lower ='Volume (Mn)',
                    datetime_format ='%d-%b-%y',
                    returnfig=True,
                    **wtmd
                    )
    try:
        fig, axes = mplf.plot(df, **config)
        
    except Exception as e:
        print(f"== Unable to process chart for {ticker} due to {e}")        
    
    axes[0].annotate(last_px, xy=(len(df) + 11, last_px), weight='bold', size =8.5)
    axes[0].annotate(f"Vol: {last_vol}M", xy =(len(df) - 50, max_px), weight='bold', size =8.0)
    axes[0].annotate(f"+/- : {pct_chg}%", xy =(len(df) - 200, max_px), weight='bold', size =8.0)
    
    fig.savefig(f'price_charts/{ticker}.png', bbox_inches='tight', pad_inches=0.1, dpi=150) #
    print(f'{stock} chart saved ==')
    plt.close('all')
    