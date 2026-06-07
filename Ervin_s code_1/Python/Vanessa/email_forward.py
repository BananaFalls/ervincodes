import os
import io
import time

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException

from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
import smtplib
from datetime import datetime

from helpers import chromedriver_helper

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
        chrome_options.add_argument(f"user-agent=Chrome/91.0.4472.124") #simulate desktop windows 10
        chrome_options.add_argument("--enable-unsafe-swiftshader") # to handle deprecated WebGL rendering
    chrome_options.add_argument("--disable-gpu")  


    service = Service(driver_path)
    driver = webdriver.Chrome(service=service, options=chrome_options)
    driver.maximize_window()
    return driver

# screenshot table from URL and return as bytes
# padding(px): add border around table
def screenshot_table(driver, url, padding=7):
    
    MAX_RETRIES = 5
    DELAY_BETWEEN_RETRIES = 2
    
    try:
        driver.get(url)
        # WebDriverWait(driver, 10).until(
        #     EC.presence_of_element_located((By.CSS_SELECTOR, "table#stock-list-sgx-breakout-counter"))
        # )

        for attempt in range(MAX_RETRIES):
            try:
                table = driver.find_element(By.CSS_SELECTOR, "table#stock-list-sgx-breakout-counter")
                tbody = table.find_element(By.TAG_NAME, "tbody")
                rows = tbody.find_elements(By.CSS_SELECTOR, "tr.content-green[itemprop='itemListElement']") # ensure tbody not empty

                if rows:
                    print(f"found {len(rows)} in tbody")
                    break
                else:
                    print(f"tbody empty, retrying ... ({attempt + 1} / {MAX_RETRIES})")
                    driver.refresh()
                    time.sleep(DELAY_BETWEEN_RETRIES)  
            except NoSuchElementException:
                print(f"tbody not found, retrying ... ({attempt + 1} / {MAX_RETRIES})")
                driver.refresh()
                time.sleep(DELAY_BETWEEN_RETRIES)

        #hide top navbar
        driver.execute_script("document.querySelector('nav.navbar').style.display = 'none';")
        
        table = driver.find_element(By.CSS_SELECTOR, "table#stock-list-sgx-breakout-counter")
        driver.execute_script("arguments[0].scrollIntoView(true);", table)
        driver.execute_script(f"arguments[0].style.padding = '{padding}px';", table)

        # capture screenshot as bytes (in-memory)
        screenshot_bytes = table.screenshot_as_png

        # Restore padding
        driver.execute_script("arguments[0].style.padding = '';", table)
        return screenshot_bytes
    except Exception as e:
        print(f"Error taking screenshot for {url}: {e}")
        return None

# Save screenshot to the current folder
def save_screenshot_to_file(screenshot_bytes, filename):
    try:
        with open(filename, 'wb') as file:
            file.write(screenshot_bytes)
        print(f"Screenshot saved as {filename}")
    except Exception as e:
        print(f"Error saving screenshot {filename}: {e}")

# send email with screenshots as attachments (in-memory)
def send_email_with_screenshots(sender, receiver, subject, body, password, screenshots):
    smtp_server = "smtp.gmail.com"
    smtp_port = 587

    msg = MIMEMultipart()
    msg['From'] = sender
    msg['To'] = receiver
    msg['Subject'] = subject
    msg.attach(MIMEText(body, 'plain'))

    # attach all in-memory screenshots
    for screenshot_name, screenshot_bytes in screenshots.items():
        with io.BytesIO(screenshot_bytes) as screenshot_io:
            part = MIMEBase('application', 'octet-stream')
            part.set_payload(screenshot_io.read())
            encoders.encode_base64(part)
            part.add_header('Content-Disposition', f'attachment; filename="{screenshot_name}.png"')
            msg.attach(part)

    # send email
    with smtplib.SMTP(smtp_server, smtp_port) as server:
        server.starttls()
        server.login(sender, password)
        server.sendmail(sender, receiver, msg.as_string())
        print("Email sent successfully")





if __name__ == "__main__":
    # CHROME WEBDRIVER
    chromedriver_dir = r"C:\Users\Jeremyojy\Desktop\Python\Vanessa\helpers\drivers"
    driver = init_driver(chromedriver_dir, headless=True)

    #SCREENSHOTS
    urls = ['https://sginvestors.io/market/sgx-breakout-price-52-week-high',
            'https://sginvestors.io/market/sgx-breakout-price-3-month-high-volume-above-average']
    screenshot_names = ['52_week_high', 
                        '3_month_high']
    screenshots = {} # key: screenshot names, value: img bytes

    #EMAIL
    # format: Monday, 1 Jan
    if os.name == 'nt':  # 'nt'== Windows
        date_format = datetime.now().strftime("<%A, %#d %b>")  # %#d works on Windows
    else:
        date_format = datetime.now().strftime("<%A, %-d %b>")  # %-d works on macOS/Linux

    sender = "ngoivanessa7@gmail.com"
    receiver = "deyuan03@gmail.com"
    password = "dksswvzdldwgkulr"
    subject = f"{date_format} SG 52week Highs"
    body = "Taken from SGInvestors.io"
    
    try:
        for index, url in enumerate(urls):
            screenshot_bytes = screenshot_table(driver, url)
            if screenshot_bytes:
                screenshots[screenshot_names[index]] = screenshot_bytes

                # Save to file in the current directory
                # filename = f"{screenshot_names[index]}.png"
                # save_screenshot_to_file(screenshot_bytes, filename)

        print("Screenshots taken")
        
        send_email_with_screenshots(sender, receiver, subject, body, password, screenshots)
    finally:
        screenshots.clear() 
        driver.quit()