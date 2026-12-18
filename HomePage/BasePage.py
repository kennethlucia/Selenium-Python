import configparser
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.firefox.service import Service
from selenium.webdriver.firefox.options import Options
from pathlib import Path
import json
import html


def load_json_data_into_memory():
    with open("page_objects_mappings.json", "r", encoding="utf-8") as file:
        data = json.load(file)
        return data


class BasePage:
    user = None
    password = None

    def __init__(self, config_file='config.ini'):
        script_dir = Path(__file__).parent
        config_file_path = script_dir.parent / 'config.ini'

        self.config = configparser.ConfigParser()
        self.config.read(config_file_path)
        self.api_key = self.config.get('api', 'key')
        self.csv_file = script_dir.parent / 'export.csv'
        self.api_url = 'https://elite.finviz.com/export.ashx?'
        self.driver = None
        self.generic_element = None
        self.json = load_json_data_into_memory()
        self.json_array = None
        self.locator_map = None
        self.failed_locators = None

    def create_firefox_driver(self):
        # Get GeckoDriver path from INI file
        geckodriver_path = self.config.get('driver', 'gecko_driver_path')

        # Create Firefox service with the driver path
        service = Service(executable_path=geckodriver_path)

        # Create Firefox options
        options = Options()

        if self.config.getboolean('browsers', 'headless'):
            options.add_argument("--headless")

        # Optional: Set Firefox binary path if specified
        if self.config.has_option('driver', 'firefox_binary_path'):
            firefox_binary = self.config.get('driver', 'firefox_binary_path')
            options.binary_location = firefox_binary

        # Create and return the driver
        driver = webdriver.Firefox(service=service, options=options)

        if self.config.getboolean('browsers', 'ad_block'):
            extension_path = self.config.get('driver', 'adblock_extension_path')
            driver.install_addon(extension_path, temporary=False)

        self.driver = driver
        return driver

    def quit(self):
        self.driver.quit()

    def get_user_login(self):
        self.user = self.config.get('user', 'username')
        self.password = self.config.get('password', 'password')

    def get_locator_map(self) -> dict:

        # Target: Flatten and restructure into {user_id: user_role}
        # We use .get() defensively inside the comprehension to handle missing nested fields safely
        # user_roles is defined as a dictionary because of { ...}

        json_data = load_json_data_into_memory()

        locators = {
            web_element.get("id"): web_element.get("element", {}).get("xpath", "Unknown")
            # users returns a list, thus get("users", [])
            for web_element in json_data.get(self.json_array, [])
        }

        return locators

    def make_locators(self):
        temp_tuple = None
        self.locator_map = self.get_locator_map()
        for key in self.locator_map.keys():
            temp_tuple = (By.XPATH, self.locator_map.get(key))
            setattr(self, key.split(".")[1], temp_tuple)

        return temp_tuple

    def format_locator_failures(self, failed_locators):
        loaded_json = load_json_data_into_memory()
        formatted_json = html.escape(json.dumps(loaded_json, indent=4))

        for by_type, locator_value in failed_locators:
            # Format the tuple to match how json.dumps() writes it
            json_pair = json.dumps({by_type: locator_value})[1:-1].strip()
            target = html.escape(json_pair)

            red_target = f'<span style="color: red; font-weight: bold;">{target}</span>'
            formatted_json = formatted_json.replace(target, red_target)

        colored_html = f"""
        <html>
        <body style="background-color: #1e1e1e; color: #d4d4d4; font-family: Consolas, monospace;">
        <pre>{formatted_json}</pre>
        </body>
        </html>
        """

        with open("locators.html", "w", encoding="utf-8") as file:
            file.write(colored_html)

    def evaluate_locators(self):
        map = self.locator_map
        locate = map.keys()
        key_list = list(locate)
        if len(key_list) > 0:
            for key in key_list:
                temp_locator = map[key]
                final_locator_tuple = (By.XPATH, temp_locator)
                number_elements = self.driver.find_elements(*final_locator_tuple)
                if len(number_elements) > 0:
                    self.driver.find_element(*final_locator_tuple).click()
                else:
                    self.failed_locators.append(final_locator_tuple)

        return self.failed_locators

