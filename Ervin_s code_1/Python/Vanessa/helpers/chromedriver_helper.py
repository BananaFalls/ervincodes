import os
import shutil
import platform
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
import subprocess

def get_chrome_version():
    chrome_path = r'C:\Program Files\Google\Chrome\Application\chrome.exe'
    if not os.path.exists(chrome_path):
        raise FileNotFoundError("Chrome is not installed or the path is incorrect.")

    # Instead of using `--version`, get version info from the executable directly
    version_info = subprocess.run(
        ["powershell", "-Command", f"(Get-Item '{chrome_path}').VersionInfo.FileVersion"],
        capture_output=True,
        text=True
    )
    chrome_version = version_info.stdout.strip()
    return chrome_version.split('.')[:3]  # Return major, minor, and build

print(get_chrome_version())

def is_driver_compatible(driver_path):
    """Check if the existing ChromeDriver is compatible with the installed Chrome version."""
    try:
        driver_version_output = subprocess.check_output([driver_path, "--version"]).decode()
        driver_version = driver_version_output.split()[1]  # Extract driver version
        chrome_version = get_chrome_version()
        if chrome_version is None:
            return False

        # Compare major and minor versions (e.g., 92.0 vs. 92.0)
        return driver_version.split('.')[0:3] == chrome_version
    except Exception as e:
        print(f"Error checking driver compatibility: {e}")
        return False

def get_webdriver(driver_dir, browser_version):
    """Download or update ChromeDriver if necessary."""
    if not os.path.exists(driver_dir):
        os.makedirs(driver_dir)
        print(f"Created directory: {driver_dir}")

    # Path for the executable
    driver_path = os.path.join(driver_dir, 'chromedriver')

    # Check if the driver exists and is compatible
    if os.path.exists(driver_path):
        if is_driver_compatible(driver_path):
            print("ChromeDriver is up-to-date and compatible.")
            return driver_path
        else:
            print("Deleting incompatible ChromeDriver...")
            try:
                os.remove(driver_path)  # Delete the executable
            except PermissionError as e:
                print(f"Error removing ChromeDriver: {e}")

    # Download the compatible ChromeDriver using webdriver_manager
    print("Downloading compatible ChromeDriver...")
    downloaded_driver_path = ChromeDriverManager().install()
    print(f"ChromeDriver downloaded to: {downloaded_driver_path}")

    # Move the downloaded ChromeDriver to the specified directory
    shutil.move(downloaded_driver_path, driver_path)
    print(f"ChromeDriver moved to: {driver_path}")
    return driver_path