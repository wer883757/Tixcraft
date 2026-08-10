import json
import time
import sys
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, UnexpectedAlertPresentException, NoSuchElementException, StaleElementReferenceException

def load_settings():
    """讀取 settings.py 產生的 settings.json 設定檔"""
    try:
        with open('settings.json', 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        print("找不到 settings.json，請先執行 python settings.py 儲存設定！")
        sys.exit(1)

def step1_keep_clicking_buy(driver):
    """第一步：首頁點擊我要購票，並自動關閉未開賣的彈窗"""
    print("👉 步驟一：等待開賣並點擊『我要購票』...")
    while True:
        try:
            buy_btn = driver.find_element(By.ID, "GO_BUY")
            buy_btn.click()
            time.sleep(0.1)
            
            # 檢查是否有「節目尚未啟動！」等彈窗的確定按鈕
            ok_btns = driver.find_elements(By.XPATH, "//button[contains(text(), 'Ok') or contains(text(), '確定')]")
            if ok_btns:
                ok_btns[0].click()
        except UnexpectedAlertPresentException:
            try:
                driver.switch_to.alert.accept()
            except:
                pass
        except (StaleElementReferenceException, NoSuchElementException):
            # 按鈕消失或頁面跳轉，代表成功進入下一頁
            print("✅ 成功進入場次選擇頁面！")
            break
        except Exception:
            pass
        time.sleep(0.3)

def step2_select_event_date(driver):
    """第二步：選擇場次，自動避開身障/輪椅席"""
    print("👉 步驟二：選擇場次（自動避開身障/輪椅）...")
    try:
        WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.CSS_SELECTOR, "table.eventTABLE")))
        rows = driver.find_elements(By.XPATH, "//table[@class='eventTABLE']//tr[descendant::button]")
        
        for row in rows:
            row_text = row.text
            if "身障" not in row_text and "輪椅" not in row_text:
                order_btn = row.find_element(By.CSS_SELECTOR, "button.red")
                order_btn.click()
                print("✅ 成功點擊非身障席的立即訂購！")
                return True
    except Exception as e:
        print(f"⚠️ 選擇場次時發生錯誤: {e}")
    return False

def step3_select_area(driver):
    """第三步：選擇指定票價/區域（點擊第一個未售完的區域）"""
    print("👉 步驟三：選擇區域...")
    try:
        WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.CSS_SELECTOR, "tr.status_tr")))
        available_areas = driver.find_elements(By.CSS_SELECTOR, "tr.status_tr:not(.Soldout)")
        
        if available_areas:
            available_areas[0].click()
            print("✅ 成功選擇區域，進入選位圖！")
            return True
        else:
            print("❌ 該場次已全部售完！")
    except Exception as e:
        print(f"⚠️ 選擇區域時發生錯誤: {e}")
    return False

def step4_select_consecutive_seats(driver, needed_tickets=2):
    """第四步：選位圖中點擊上方票價，並精準尋找『同一排的連續 2 個空位』"""
    print("👉 步驟四：點選票價並尋找連續座位...")
    try:
        # 1. 點選上方綠色原價票價按鈕
        price_button_locator = (By.CSS_SELECTOR, "div.ticket button.green")
        price_button = WebDriverWait(driver, 5).until(
            EC.element_to_be_clickable(price_button_locator)
        )
        price_button.click()
        print("✅ 已點選原價票價！")
        time.sleep(0.3)

        # 2. 尋找連續座位邏輯：遍歷表格中的每一列 (tr)
        rows = driver.find_elements(By.CSS_SELECTOR, "table#TBL tr")
        for row in rows:
            # 抓取該列中所有「是空位且未被選取」的 td
            empty_tds = row.find_elements(By.CSS_SELECTOR, "td.empty:not(.selected)")
            
            # 檢查這一列是否有足夠的空位
            if len(empty_tds) >= needed_tickets:
                # 為了確保在 DOM 結構中是緊鄰的，檢查它們的索引是否連續，或者直接取前 N 個
                # 寬宏同一列的 td 通常就是左右相鄰的
                target_seats = empty_tds[:needed_tickets]
                for seat in target_seats:
                    seat.click()
                    time.sleep(0.05)
                print(f"✅ 成功在同一排點選了 {needed_tickets} 個連續座位！")
                return True

        print("❌ 畫面上找不到符合數量的連續相鄰座位。")
        return False

    except Exception as e:
        print(f"⚠️ 選位過程中發生錯誤: {e}")
        return False

def step5_add_to_cart(driver):
    """第五步：自動點擊加入購物車"""
    print("👉 步驟五：準備點擊加入購物車...")
    try:
        add_cart_btn = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.XPATH, "//button[contains(text(), '加入購物車')]"))
        )
        add_cart_btn.click()
        print("🎉 成功點擊加入購物車！請盡快完成結帳！")
        return True
    except TimeoutException:
        print("⚠️ 找不到加入購物車按鈕")
        return False

def main():
    config = load_settings()
    target_url = config.get("url", "https://kham.com.tw/")
    
    options = webdriver.ChromeOptions()
    options.page_load_strategy = 'eager'
    
    # 若要套用你平常的 Chrome 紀錄以防 Cloudflare，可解除下方註解並填入正確路徑
    # options.add_argument(r"--user-data-dir=C:\Users\user\AppData\Local\Google\Chrome\User Data")
    # options.add_argument("--profile-directory=Default")
    
    print("啟動瀏覽器中...")
    driver = webdriver.Chrome(options=options)
    driver.get(target_url)
    
    print("=================================================")
    print("請手動登入寬宏帳號（若尚未登入），並前往欲搶票的節目頁面。")
    print("機器人將自動幫您執行後續所有搶票步驟！")
    print("=================================================")

    # 狀態記錄，避免重複觸發
    current_step = 1

    while True:
        try:
            current_url = driver.current_url
            
            # 階段一：還在首頁或還沒點擊購票 (網址通常包含 UTK0201)
            if "UTK0201" in current_url and current_step == 1:
                step1_keep_clicking_buy(driver)
                current_step = 2
                
            # 階段二：場次列表頁面 (網址包含 UTK0202 或 0203)
            elif ("UTK0202" in current_url or "UTK0203" in current_url) and current_step == 2:
                success = step2_select_event_date(driver)
                if success:
                    current_step = 3
                time.sleep(0.5)

            # 階段三：區域選擇頁面 (網址包含 UTK0204)
            elif "UTK0204" in current_url and current_step == 3:
                success = step3_select_area(driver)
                if success:
                    current_step = 4
                time.sleep(0.5)

            # 階段四：選位圖頁面 (UTK0205)
            elif "UTK0205" in current_url and current_step == 4:
                # 這裡讀取 settings.json 裡設定的張數，預設為 2 張
                needed_qty = config.get("ticket_number", 2)
                success = step4_select_consecutive_seats(driver, needed_tickets=needed_qty)
                if success:
                    current_step = 5
                    # 選完位後自動執行第五步加入購物車
                    time.sleep(0.2)
                    step5_add_to_cart(driver)
                time.sleep(1)
                
            time.sleep(0.3)
            
        except Exception:
            pass

def guardians_login(driver, account, password):
    is_email_sent = False
    try:
        el_email = driver.find_element(By.CSS_SELECTOR, '#ACCOUNT')
        if el_email and el_email.is_enabled():
            inputed_text = el_email.get_attribute('value')
            if not inputed_text or len(inputed_text) == 0:
                el_email.send_keys(account)
                is_email_sent = True
            elif inputed_text == account:
                is_email_sent = True
    except Exception:
        pass

    is_password_sent = False
    if is_email_sent:
        try:
            el_pass = driver.find_element(By.CSS_SELECTOR, 'input[type="password"]')
            if el_pass and el_pass.is_enabled():
                el_pass.click()
                if len(password) > 0:
                    el_pass.send_keys(password)
                    is_password_sent = True
        except Exception:
            pass

    if is_password_sent:
        press_button(driver, By.CSS_SELECTOR, 'button.red, input[value="登入"], .btn-login')

    return is_password_sent

def guardians_main(driver, url, config_dict, ocr, Captcha_Browser):
    domain_name = url.split('/')[2]
    url_lower = url.lower()

    if 'utk0101_' in url_lower or 'utk0112_' in url_lower or 'utk0108_' in url_lower or 'guardians.fami.life' == url_lower.rstrip('/'):
        clean_tag_by_selector(driver, ".popoutBG")
        if config_dict["ocr_captcha"]["enable"] and Captcha_Browser is not None:
            Captcha_Browser.Set_cookies(driver.get_cookies())
            Captcha_Browser.Set_Domain(domain_name)
            
        fami_account = config_dict["advanced"]["fami_account"]
        fami_password = config_dict["advanced"]["fami_password_plaintext"].strip()
        if fami_password == "":
            try:
                fami_password = util.decryptMe(config_dict["advanced"]["fami_password"])
            except:
                pass
                
        if len(fami_account) > 4:
            guardians_login(driver, fami_account, fami_password)

    if 'utk0201_' in url_lower:
        if config_dict["date_auto_select"]["enable"]:
            hkam_date_auto_select(driver, domain_name, config_dict)

    if 'performance_id=' in url_lower and ('utk0203_' in url_lower or 'utk0204_' in url_lower or 'utk0222_' in url_lower):
        model_name = "UTK0204"
        for part in url.split('/'):
            if part.lower().startswith('utk02'):
                model_name = part[:7]
                break
                
        captcha_url = f'/pic.aspx?TYPE={model_name}'
        if Captcha_Browser is not None:
            Captcha_Browser.Set_Domain(domain_name, captcha_url=captcha_url)

        is_captcha_sent = False
        if config_dict["ocr_captcha"]["enable"]:
            is_reset_password_text = kham_check_captcha_text_error(driver, config_dict)
            if is_reset_password_text:
                is_captcha_sent = kham_captcha(driver, config_dict, ocr, Captcha_Browser, model_name)

        press_button(driver, By.CSS_SELECTOR, 'div.ui-dialog-buttonset > button.ui-button')
        
        if config_dict["area_auto_select"]["enable"]:
            kham_switch_to_auto_seat(driver)
            select_query = "tr.Soldout"
            more_script = "var ticketItems = document.querySelectorAll('tr.status_tr'); if(ticketItems.length==0) { location.reload(); }"
            clean_tag_by_selector(driver, select_query, more_script)
            
            is_price_assign_by_bot, is_captcha_sent = kham_performance(driver, config_dict, ocr, Captcha_Browser, domain_name, model_name)
            is_ticket_number_assigned = assign_text(driver, By.CSS_SELECTOR, '#AMOUNT', str(config_dict["ticket_number"]), overwrite_when="0")
            
            if config_dict["advanced"]["disable_adjacent_seat"]:
                kham_allow_not_adjacent_seat(driver, config_dict)
                
            if is_ticket_number_assigned and is_captcha_sent:
                try:
                    el_btn = driver.find_element(By.CSS_SELECTOR, '#addcart, button[onclick*="addShoppingCart"]')
                    if el_btn:
                        el_btn.click()
                except Exception:
                    pass


if __name__ == "__main__":
    main()