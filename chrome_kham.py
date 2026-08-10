import json
import time
import sys
import os
import random
import base64
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# 載入 ddddocr 模組
try:
    import ddddocr
    ocr = ddddocr.DdddOcr(show_ad=False)
except ImportError:
    ocr = None
    print("⚠️ 尚未安裝 ddddocr 模組，將無法自動辨識驗證碼。")

# MaxBot 暫停控制檔案
IDLE_FILE = "MAXBOT_INT28_IDLE.txt"

def is_paused():
    """檢查暫停檔案是否存在"""
    return os.path.exists(IDLE_FILE)

def check_pause_status():
    """卡住程式，直到使用者按下 GUI 的「接續搶票」，且完全安靜無干擾文字"""
    while is_paused():
        time.sleep(0.5)

def load_settings():
    """讀取 settings.json 設定檔"""
    try:
        with open('settings.json', 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        print("找不到 settings.json，請先使用 GUI 儲存設定！")
        sys.exit(1)

def parse_keywords(keyword_str):
    """解析 GUI 中的關鍵字字串格式"""
    if not keyword_str:
        return []
    try:
        return json.loads(f"[{keyword_str}]")
    except:
        return [k.strip() for k in keyword_str.split(',') if k.strip()]

def block_ads_and_trackers(driver):
    """利用 CDP 阻擋廣告，極速載入網頁"""
    blocked_urls = ["*google-analytics.com*", "*googletagmanager.com*", "*facebook.net*", "*facebook.com*", "*doubleclick.net*"]
    try:
        driver.execute_cdp_cmd('Network.setBlockedURLs', {"urls": blocked_urls})
        driver.execute_cdp_cmd('Network.enable', {})
    except:
        pass

def step1_keep_clicking_buy(driver):
    """第一步：點擊我要購票"""
    try:
        buy_btns = driver.find_elements(By.CSS_SELECTOR, "#GO_BUY, #buy_btn, .btn-buy, button.red, div.goNext")
        if buy_btns:
            # 確保按鈕在可視範圍內
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", buy_btns[0])
            time.sleep(0.1)
            driver.execute_script("arguments[0].click();", buy_btns[0])
            return True
    except:
        pass
    return False

def step2_select_event_date(driver):
    """第二步：選擇場次 (避開身障/輪椅席)"""
    try:
        rows = driver.find_elements(By.XPATH, "//tr[descendant::button[@id='buy_btn' or contains(@class, 'red')]]")
        for row in rows:
            if "身障" not in row.text and "輪椅" not in row.text:
                btn = row.find_element(By.CSS_SELECTOR, "button#buy_btn, button.red")
                driver.execute_script("arguments[0].click();", btn)
                return True
                
        btns = driver.find_elements(By.CSS_SELECTOR, "button#buy_btn, button.red")
        for btn in btns:
            if btn.is_enabled():
                driver.execute_script("arguments[0].click();", btn)
                return True
    except:
        pass
    return False

def step3_select_area(driver, config):
    """第三步：套用 GUI 設定尋找目標區域"""
    area_settings = config.get("area_auto_select", {})
    area_mode = area_settings.get("mode", "random")
    area_keyword_str = area_settings.get("area_keyword", "")
    exclude_keyword_str = config.get("keyword_exclude", "")
    needed_qty = config.get("ticket_number", 2)
    
    area_keywords = parse_keywords(area_keyword_str)
    exclude_keywords = parse_keywords(exclude_keyword_str)

    try:
        rows = driver.find_elements(By.CSS_SELECTOR, "tr.saleTr, tr.status_tr")
        valid_rows = []
        for row in rows:
            row_text = row.text
            if not row_text: continue
            if "售完" in row_text or "Soldout" in row_text: continue
                
            tokens = row_text.split()
            if tokens and tokens[-1].isdigit() and int(tokens[-1]) < needed_qty:
                continue
            
            if any(ex_kw in row_text for ex_kw in exclude_keywords if ex_kw):
                continue
                
            is_matched = True if not area_keywords else False
            for kw in area_keywords:
                if all(sub_kw in row_text for sub_kw in kw.split(' ')):
                    is_matched = True
                    break
            
            if is_matched:
                valid_rows.append(row)
                
        if not valid_rows:
            return False
            
        if area_mode == "random": target_row = random.choice(valid_rows)
        elif area_mode == "from bottom to top": target_row = valid_rows[-1]
        else: target_row = valid_rows[0]
            
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", target_row)
        time.sleep(0.1)
        driver.execute_script("arguments[0].click();", target_row)
        return True
    except:
        pass
    return False

def step4_select_seats(driver, needed_tickets=2):
    """第四步：智慧選位 (連號優先 ➔ 散位備案)"""
    try:
        try:
            price_button = WebDriverWait(driver, 1).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "div.ticket button.green, ul.ticket-price li"))
            )
            driver.execute_script("arguments[0].click();", price_button)
            time.sleep(0.1)
        except:
            pass

        WebDriverWait(driver, 2).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "td[style*='seat-empty']"))
        )

        rows = driver.find_elements(By.CSS_SELECTOR, "table#TBL tr")
        for row in rows:
            empty_tds = row.find_elements(By.CSS_SELECTOR, "td[style*='seat-empty']")
            if len(empty_tds) >= needed_tickets:
                target_seats = empty_tds[:needed_tickets]
                for seat in target_seats:
                    driver.execute_script("arguments[0].click();", seat)
                print(f"✅ 已為您點選了 {needed_tickets} 個【連續】座位！")
                return True

        all_empty_tds = driver.find_elements(By.CSS_SELECTOR, "td[style*='seat-empty']")
        if len(all_empty_tds) >= needed_tickets:
            target_seats = all_empty_tds[:needed_tickets]
            for seat in target_seats:
                driver.execute_script("arguments[0].click();", seat)
            print(f"✅ 已為您湊齊 {needed_tickets} 個【散位】！")
            return True

        return False
    except:
        return False

def step5_auto_captcha_and_submit(driver):
    """第五步：同步擷取驗證碼，喚醒 Angular 框架強制輸入並送出"""
    global ocr
    if not ocr: 
        print("⚠️ ddddocr 未啟用，無法自動辨識。")
        return False

    try:
        # 1. 抓取輸入框
        captcha_input = WebDriverWait(driver, 1.5).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "#CHK, input[placeholder*='驗證碼']"))
        )
        
        # 2. 確保圖片完全載入後擷取 base64
        driver.set_script_timeout(3)
        img_base64 = driver.execute_async_script("""
            var callback = arguments[arguments.length - 1];
            var img = document.getElementById('chk_pic');
            if (!img) { callback(null); return; }
            
            function grab() {
                var canvas = document.createElement('canvas');
                canvas.width = img.naturalWidth || 120;
                canvas.height = img.naturalHeight || 40;
                var ctx = canvas.getContext('2d');
                ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
                callback(canvas.toDataURL('image/png').split(',')[1]);
            }
            
            if (img.complete && img.naturalWidth > 0) {
                grab();
            } else {
                img.onload = grab;
                img.onerror = function() { callback(null); };
            }
        """)

        if not img_base64:
            print("⚠️ 無法擷取驗證碼圖片，網頁可能尚未載入完成。")
            return False

        # 3. ddddocr 進行辨識
        img_bytes = base64.b64decode(img_base64)
        res = ocr.classification(img_bytes)
        
        # 去除所有空白與換行，確保驗證碼純淨
        if res:
            res = res.strip().replace(" ", "").replace("\n", "")
            
        if not res or len(res) != 4:
            print(f"⚠️ 辨識失敗或長度不對 ({res})，要求刷新換圖...")
            driver.execute_script("document.getElementById('chk_pic').click();")
            time.sleep(0.5)
            return False

        # 4. 【雙重保險輸入法】先強迫畫面捲動到正中央，避免 footer 遮擋
        try:
            # 將元素移至畫面中央，徹底避開 "element not interactable" 報錯
            driver.execute_script("arguments[0].scrollIntoView({behavior: 'instant', block: 'center', inline: 'center'});", captcha_input)
            time.sleep(0.1)
            
            captcha_input.click()
            captcha_input.clear()
            captcha_input.send_keys(res)
            
            # 再次用 JS 派發事件提醒 Angular
            driver.execute_script("arguments[0].dispatchEvent(new Event('input', { bubbles: true }));", captcha_input)
            driver.execute_script("arguments[0].dispatchEvent(new Event('change', { bubbles: true }));", captcha_input)
        except Exception as e:
            # 若 send_keys 依然失敗，使用原生 JS Setter 強制寫入並派發鍵盤事件
            js_fill = """
            var input = arguments[0];
            var value = arguments[1];
            
            // 繞過 Angular 綁定攔截
            var nativeInputValueSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
            if(nativeInputValueSetter) {
                nativeInputValueSetter.call(input, value);
            } else {
                input.value = value;
            }
            
            input.dispatchEvent(new Event('input', { bubbles: true }));
            input.dispatchEvent(new Event('change', { bubbles: true }));
            input.dispatchEvent(new Event('blur', { bubbles: true }));
            """
            driver.execute_script(js_fill, captcha_input, res)
        
        print(f"🤖 OCR 已強制且完美注入驗證碼：【{res}】")
        
        # 5. 極速點擊加入購物車
        # ⚠️ 延長停頓時間至 0.3 秒，讓 Angular 確實把值更新到內部系統，否則按鈕會吃到空值
        time.sleep(0.3) 
        js_click_cart = """
        let btn1 = document.querySelector('div.addCart button'); // 富邦
        let btn2 = document.querySelector('button[onclick*="addShoppingCart"]'); // 寬宏
        let btn3 = document.querySelector('a[onclick*="chkCart"]'); // 年代
        let btn4 = document.querySelector('#addcart, .btn-login, button.red'); // 備用
        
        let targetBtn = btn1 || btn2 || btn3 || btn4;
        if (targetBtn && !targetBtn.disabled) {
            targetBtn.click();
            return true;
        }
        
        let allBtns = document.querySelectorAll('button, a.btn');
        for(let b of allBtns) {
            if(b.innerText.includes('購物') && !b.disabled) {
                b.click();
                return true;
            }
        }
        return false;
        """
        if driver.execute_script(js_click_cart):
            print("✅ 成功極速點擊『加入購物車』！等待伺服器回應...")
            return True
        else:
            print("⚠️ 找不到『加入購物車』的按鈕或按鈕尚未解鎖！")
            return False

    except Exception as e:
        print(f"⚠️ 驗證碼處理發生不可預期錯誤 (已攔截): {e}")
        return False

def monitor_and_handle_alerts(driver):
    """攔截彈窗，並回傳狀態讓主程式決定下一步"""
    status = "OK"
    try:
        alert = driver.switch_to.alert
        alert_text = alert.text
        
        # 把「空值」也加入重刷條件，中斷死迴圈
        if "驗證碼" in alert_text and ("錯誤" in alert_text or "空值" in alert_text or "不正確" in alert_text):
            print(f"❌ 驗證碼被擋 ({alert_text})，機器人將自動重刷...")
            alert.accept()
            
            js_reload = """
            let img = document.getElementById('chk_pic');
            if(img) {
                let url = new URL(img.src, window.location.origin);
                url.searchParams.set('ts', new Date().getTime());
                img.src = url.toString();
            }
            """
            driver.execute_script(js_reload)
            time.sleep(0.3)
            status = "CAPTCHA_ERROR"
            
        elif "座位" in alert_text or "被選擇" in alert_text or "售出" in alert_text or "重新" in alert_text:
            print(f"❌ 劃位失敗 ({alert_text})，重新選位...")
            alert.accept()
            time.sleep(0.3)
            status = "SEAT_ERROR"
            
        else:
            alert.accept()
    except:
        pass
    return status

def main():
    config = load_settings()
    target_url = config.get("homepage", "https://guardians.fami.life/UTK0101_")
    needed_qty = config.get("ticket_number", 2)
    
    options = webdriver.ChromeOptions()
    options.page_load_strategy = 'eager' 
    
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    options.add_argument("--disable-blink-features=AutomationControlled")
    
    print("啟動無痕安全瀏覽器中...")
    driver = webdriver.Chrome(options=options)
    
    # 🚀 根據使用者的設定，自動縮小並定位視窗 (與 tixcraft 相同邏輯)
    window_size_str = config.get("advanced", {}).get("window_size", "")
    if window_size_str:
        try:
            parts = window_size_str.split(',')
            width = int(parts[0])
            height = int(parts[1])
            driver.set_window_size(width, height)
            if len(parts) >= 3:
                driver.set_window_position(int(parts[2]), 0)
            print(f"✅ 已自動縮小並定位視窗: {window_size_str}")
        except Exception as e:
            print(f"⚠️ 視窗大小設定失敗: {e}")

    block_ads_and_trackers(driver)
    
    driver.get(target_url)
    
    print("=================================================")
    print("【靜音極速版】啟動成功！")
    print("請自行登入帳號。需要接管操作時，請善用 GUI 的「暫停/接續」按鈕。")
    print("=================================================")

    last_action_url = ""
    seats_selected = False 

    while True:
        try:
            alert_status = monitor_and_handle_alerts(driver)
            if alert_status == "SEAT_ERROR":
                seats_selected = False 
            
            check_pause_status()
            
            current_url = driver.current_url
            
            if "UTK0205" not in current_url:
                seats_selected = False

            if current_url == last_action_url:
                time.sleep(0.2)
                continue

            if "UTK0101" in current_url:
                if step1_keep_clicking_buy(driver):
                    last_action_url = current_url

            elif "UTK0201" in current_url:
                if step2_select_event_date(driver):
                    last_action_url = current_url

            elif "UTK0204" in current_url or "UTK0203" in current_url:
                if step3_select_area(driver, config):
                    last_action_url = current_url

            elif "UTK0205" in current_url:
                if not seats_selected:
                    has_seats = step4_select_seats(driver, needed_tickets=needed_qty)
                    if has_seats:
                        seats_selected = True 
                        time.sleep(0.1)
                    else:
                        time.sleep(1)
                        driver.refresh()
                        continue
                
                if seats_selected:
                    step5_auto_captcha_and_submit(driver)
                    time.sleep(1.0) 
            
            elif "UTK0206" in current_url:
                print("🎉🎉🎉 搶票成功！已進入結帳畫面！")
                while True: time.sleep(10)
                
            time.sleep(0.2)
            
        except Exception:
            time.sleep(0.2)

if __name__ == "__main__":
    main()