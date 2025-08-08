import os
import time
import random
import pickle
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException
from webdriver_manager.chrome import ChromeDriverManager

# Configuración de delays (en segundos)
DELAY_MIN = 3  # Delay mínimo entre acciones
DELAY_MAX = 7  # Delay máximo entre acciones
LOAD_PAGE_DELAY = 10  # Delay para carga de páginas
ACTION_DELAY = 2  # Delay entre acciones rápidas
MAX_ATTEMPTS = 5  # Intentos máximos para operaciones críticas

# Configuración de rutas
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
EXCEL_PATH = os.path.join(BASE_DIR, "DATA VUR.xlsx")
PDF_DIR = os.path.join(BASE_DIR, "pdfs_descargados")
COOKIES_FILE = os.path.join(BASE_DIR, "cookies.pkl")
os.makedirs(PDF_DIR, exist_ok=True)

def random_delay():
    """Retraso aleatorio entre acciones para parecer más humano"""
    time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))

def small_delay():
    """Pequeño retraso para operaciones rápidas"""
    time.sleep(random.uniform(0.5, ACTION_DELAY))

def verificar_pdf(ruta_pdf):
    """Verifica si el PDF se descargó correctamente"""
    if not os.path.exists(ruta_pdf):
        return False
    # Esperar a que el archivo termine de descargarse
    tiempo_inicio = time.time()
    while time.time() - tiempo_inicio < 30:  # Esperar máximo 30 segundos
        try:
            size = os.path.getsize(ruta_pdf)
            if size > 1000:  # PDF válido debe ser mayor a 1KB
                return True
            time.sleep(1)
        except OSError:
            time.sleep(1)
    return False

def find_element_multiple_methods(driver, selectors, attempts=MAX_ATTEMPTS, delay=1):
    """Busca un elemento usando múltiples métodos con reintentos"""
    for attempt in range(attempts):
        for selector in selectors:
            try:
                if selector['type'] == 'css':
                    return driver.find_element(By.CSS_SELECTOR, selector['value'])
                elif selector['type'] == 'xpath':
                    return driver.find_element(By.XPATH, selector['value'])
                elif selector['type'] == 'js':
                    element = driver.execute_script(f"return document.querySelector('{selector['value']}')")
                    if element:
                        return element
                elif selector['type'] == 'style':
                    elements = driver.find_elements(By.CSS_SELECTOR, selector['tag'] or '*')
                    for el in elements:
                        styles = driver.execute_script("return window.getComputedStyle(arguments[0])", el)
                        match = True
                        for prop, val in selector['style'].items():
                            if styles.getPropertyValue(prop) != val:
                                match = False
                                break
                        if match:
                            return el
            except Exception as e:
                continue
        
        if attempt < attempts - 1:
            print(f"Intento {attempt + 1} fallido, reintentando...")
            time.sleep(delay)
    
    raise NoSuchElementException(f"No se pudo encontrar el elemento con los selectores: {selectors}")

def is_anti_bot_page(driver):
    """Detecta si la página tiene protección anti-bot"""
    anti_bot_indicators = [
        "Cloudflare", "DDoS protection", "CAPTCHA", "security check",
        "Access denied", "Verification", "unusual traffic", "bot detected",
        "distilCaptcha", "PerimeterX", "Incapsula", "human verification"
    ]
    
    # Verificar título y cuerpo de la página
    page_text = driver.page_source.lower()
    for indicator in anti_bot_indicators:
        if indicator.lower() in page_text:
            print(f"⚠️ Detectada protección anti-bot: {indicator}")
            return True
    
    # Verificar iframes de CAPTCHA
    try:
        captcha_frames = driver.find_elements(By.XPATH, "//iframe[contains(@src,'recaptcha') or contains(@src,'captcha')]")
        if captcha_frames:
            print("⚠️ Detectado iframe de CAPTCHA")
            return True
    except:
        pass
    
    # Verificar elementos de verificación
    try:
        verification_elements = driver.find_elements(By.XPATH, "//*[contains(text(),'Verification') or contains(text(),'Verify')]")
        if verification_elements:
            print("⚠️ Detectado elemento de verificación")
            return True
    except:
        pass
    
    # Verificar cambios inesperados en el título o URL
    try:
        if "captcha" in driver.title.lower() or "verify" in driver.title.lower():
            return True
    except:
        pass
    
    return False

def esperar_y_cambiar_iframe(driver, wait):
    """Maneja el cambio al iframe correcto con múltiples estrategias y tiempos de espera"""
    for attempt in range(MAX_ATTEMPTS):
        try:
            # Volver al contenido principal
            driver.switch_to.default_content()
            small_delay()
            
            # Esperar a que la página esté completamente cargada
            wait.until(lambda d: d.execute_script('return document.readyState') == 'complete')
            
            # Estrategias para encontrar el iframe principal
            iframe_locators = [
                {'type': 'xpath', 'value': "//iframe[contains(@src,'DatosBasicosTierras')]"},
                {'type': 'xpath', 'value': "//iframe[contains(@id,'frame')]"},
                {'type': 'css', 'value': "iframe[src*='vur']"},
                {'type': 'css', 'value': "iframe:first-of-type"},
                {'type': 'js', 'value': "document.querySelector('iframe')"}
            ]
            
            # Intentar cada estrategia con tiempo de espera progresivo
            tiempo_espera = (attempt + 1) * 2  # Espera progresiva
            
            for locator in iframe_locators:
                try:
                    iframe = WebDriverWait(driver, tiempo_espera).until(
                        EC.presence_of_element_located((By.XPATH, locator['value'])) if locator['type'] == 'xpath' else
                        EC.presence_of_element_located((By.CSS_SELECTOR, locator['value']))
                    )
                    driver.switch_to.frame(iframe)
                    print(f"✅ Iframe principal encontrado con {locator['type']}: {locator['value']}")
                    
                    # Buscar iframe interno con múltiples estrategias
                    iframe_interno_locators = [
                        {'type': 'xpath', 'value': "//iframe[contains(@src,'formulario')]"},
                        {'type': 'css', 'value': "iframe[src*='form']"},
                        {'type': 'css', 'value': "iframe:nth-of-type(2)"},
                        {'type': 'js', 'value': "document.querySelectorAll('iframe')[1]"}
                    ]
                    
                    for interno_locator in iframe_interno_locators:
                        try:
                            iframe_interno = WebDriverWait(driver, tiempo_espera/2).until(
                                EC.presence_of_element_located((By.XPATH, interno_locator['value'])) if interno_locator['type'] == 'xpath' else
                                EC.presence_of_element_located((By.CSS_SELECTOR, interno_locator['value']))
                            )
                            driver.switch_to.frame(iframe_interno)
                            print(f"✅ Iframe interno encontrado con {interno_locator['type']}: {interno_locator['value']}")
                            return True
                        except:
                            continue
                    
                    # Si no hay iframe interno, continuar
                    print("No se encontró iframe interno, continuando...")
                    return True
                    
                except:
                    continue
            
            # Si ninguna estrategia funcionó
            raise NoSuchElementException(f"No se pudo encontrar el iframe principal después de {len(iframe_locators)} estrategias")
            
        except Exception as e:
            print(f"Error al cambiar iframes (intento {attempt + 1}): {str(e)}")
            if attempt < MAX_ATTEMPTS - 1:
                driver.switch_to.default_content()
                driver.refresh()
                random_delay()
                continue
            raise

def seleccionar_referencia_catastral(driver, wait):
    """Función robusta para seleccionar 'Referencia Catastral'"""
    selectors = [
        {'type': 'css', 'value': "select[id*='criterio']"},
        {'type': 'xpath', 'value': "//select[contains(@id,'criterio')]"},
        {'type': 'js', 'value': "#criterio"},
        {'type': 'style', 'tag': "select", 'style': {
            'height': '34px',
            'padding': '6px 12px',
            'border-radius': '4px',
            'border': '1px solid rgb(204, 204, 204)'
        }}
    ]
    
    for attempt in range(MAX_ATTEMPTS):
        try:
            print(f"\nIntento {attempt + 1}/{MAX_ATTEMPTS} de seleccionar Referencia Catastral")
            
            # Buscar el dropdown usando múltiples métodos
            dropdown = find_element_multiple_methods(driver, selectors)
            
            # Scroll al elemento con comportamiento humano
            driver.execute_script("arguments[0].scrollIntoView({block: 'center', behavior: 'smooth'});", dropdown)
            small_delay()
            
            # Esperar a que sea interactuable
            wait.until(EC.element_to_be_clickable(dropdown))
            small_delay()
            
            # Método 1: Selección directa con JavaScript
            try:
                driver.execute_script("""
                    const select = arguments[0];
                    select.value = '3'; // Valor para Referencia Catastral
                    const event = new Event('change', { bubbles: true });
                    select.dispatchEvent(event);
                    // Disparar otros eventos por si acaso
                    select.dispatchEvent(new Event('input'));
                    select.dispatchEvent(new Event('blur'));
                """, dropdown)
                small_delay()
                
                # Verificar selección
                selected_value = driver.execute_script("return arguments[0].value", dropdown)
                if selected_value == '3':
                    print("✅ Referencia Catastral seleccionada (método JS)")
                    return True
                else:
                    print(f"Valor seleccionado incorrecto: {selected_value}")
            except Exception as js_error:
                print(f"Intento JS fallido: {js_error}")
            
            # Método 2: Selección con Selenium
            try:
                select = Select(dropdown)
                select.select_by_value('3')
                small_delay()
                
                # Verificar selección
                if select.first_selected_option.get_attribute("value") == '3':
                    print("✅ Referencia Catastral seleccionada (método Selenium)")
                    return True
                else:
                    select.select_by_visible_text("REFERENCIA CATASTRAL")
                    small_delay()
                    if "REFERENCIA CATASTRAL" in select.first_selected_option.text.upper():
                        print("✅ Referencia Catastral seleccionada (por texto)")
                        return True
            except Exception as sel_error:
                print(f"Intento Selenium fallido: {sel_error}")
            
            # Método 3: Simulación de teclado/mouse
            try:
                ActionChains(driver).move_to_element(dropdown).click().pause(1).perform()
                small_delay()
                
                # Enviar teclas para seleccionar la opción
                ActionChains(driver).send_keys(Keys.ARROW_DOWN).pause(0.5).send_keys(
                    Keys.ARROW_DOWN).pause(0.5).send_keys(
                    Keys.ENTER).perform()
                small_delay()
                
                # Verificar selección
                selected_text = driver.execute_script(
                    "return arguments[0].options[arguments[0].selectedIndex].text", dropdown)
                if "REFERENCIA CATASTRAL" in selected_text.upper():
                    print("✅ Referencia Catastral seleccionada (método teclado)")
                    return True
            except Exception as ac_error:
                print(f"Intento ActionChains fallido: {ac_error}")
            
            # Si llegamos aquí, todos los métodos fallaron
            print("⚠️ Todos los métodos directos fallaron, intentando alternativas...")
            
            # Método alternativo: Click en opción específica
            try:
                options = dropdown.find_elements(By.TAG_NAME, 'option')
                for option in options:
                    if "REFERENCIA CATASTRAL" in option.text.upper():
                        option.click()
                        small_delay()
                        print("✅ Referencia Catastral seleccionada (click directo en opción)")
                        return True
            except Exception as opt_error:
                print(f"Intento click directo fallido: {opt_error}")
            
            raise Exception("Todos los métodos de selección fallaron")
            
        except Exception as e:
            print(f"❌ Intento {attempt + 1} fallido: {str(e)}")
            if is_anti_bot_page(driver):
                raise Exception("Página anti-bot detectada, deteniendo ejecución")
            
            if attempt < MAX_ATTEMPTS - 1:
                print(f"Reintentando en {DELAY_MIN} segundos...")
                random_delay()
                # Recargar página si es necesario
                if attempt > 1:
                    driver.refresh()
                    small_delay()
                    esperar_y_cambiar_iframe(driver, wait)
            else:
                print("❌ No se pudo seleccionar Referencia Catastral")
                return False

def login_manual_con_captcha(driver, wait):
    """Maneja el login manual con CAPTCHA"""
    print("\n=== INICIANDO SESIÓN MANUAL ===")
    login_url = "https://www.vur.gov.co/siteminderagent/forms_es-ES/loginsnr.fcc"
    
    try:
        driver.get(login_url)
        wait.until(EC.url_contains("loginsnr.fcc"))
        random_delay()
        
        if is_anti_bot_page(driver):
            print("⚠️ Se detectó página de verificación anti-bot")
            print("Por favor completa el CAPTCHA manualmente en el navegador...")
        else:
            print("Página de login cargada correctamente")
        
        # Ingresar credenciales
        username = wait.until(EC.presence_of_element_located((By.ID, "username")))
        username.clear()
        username.send_keys("OVILLANUEVAA")
        small_delay()
        
        password = wait.until(EC.presence_of_element_located((By.ID, "password")))
        password.clear()
        password.send_keys("eSemps23+")
        small_delay()
        
        print("Credenciales ingresadas, por favor completa el CAPTCHA manualmente...")
        
        # Esperar input manual para continuar
        input("Presiona ENTER en la consola después de completar el CAPTCHA y el login...")
        
        # Verificar login exitoso
        WebDriverWait(driver, 120).until(lambda d: "loginsnr.fcc" not in d.current_url)
        print("✅ Login exitoso, guardando cookies...")
        
        # Guardar cookies para sesiones futuras
        with open(COOKIES_FILE, 'wb') as file:
            pickle.dump(driver.get_cookies(), file)
        
        return True
        
    except Exception as e:
        print(f"❌ Error durante el login manual: {str(e)}")
        return False

def cargar_cookies(driver):
    """Carga las cookies de sesión si existen"""
    if not os.path.exists(COOKIES_FILE):
        return False
    
    try:
        print("Cargando cookies de sesión previa...")
        driver.get("https://www.vur.gov.co")
        small_delay()
        
        with open(COOKIES_FILE, 'rb') as file:
            cookies = pickle.load(file)
            for cookie in cookies:
                # Asegurar que el dominio sea correcto
                if 'domain' in cookie:
                    if cookie['domain'].startswith('.'):
                        cookie['domain'] = cookie['domain'][1:]
                try:
                    driver.add_cookie(cookie)
                except Exception as e:
                    print(f"⚠️ Error al agregar cookie: {str(e)}")
        
        # Refrescar para aplicar cookies
        driver.refresh()
        small_delay()
        return True
        
    except Exception as e:
        print(f"Error al cargar cookies: {str(e)}")
        return False

def descargar_pdf(driver, ref):
    """Intenta descargar el PDF para una referencia dada"""
    try:
        # Localizar botón de impresión/búsqueda
        print("Buscando botón para generar PDF...")
        btn_selectors = [
            {'type': 'css', 'value': "button[id*='buscar'], button[id*='imprimir'], button[id*='pdf']"},
            {'type': 'xpath', 'value': "//button[contains(@id,'buscar') or contains(@id,'imprimir') or contains(@id,'pdf')]"}
        ]
        boton = find_element_multiple_methods(driver, btn_selectors)
        
        # Scroll y click
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", boton)
        small_delay()
        boton.click()
        print("Botón de búsqueda/impresión clickeado")
        random_delay()
        
        # Método 1: Ctrl+P para imprimir
        try:
            print("Intentando método Ctrl+P...")
            ActionChains(driver).key_down(Keys.CONTROL).send_keys('p').key_up(Keys.CONTROL).perform()
            small_delay()
            ActionChains(driver).send_keys(Keys.ENTER).perform()
            print("Comando de impresión enviado")
            random_delay()
        except Exception as e:
            print(f"Error con Ctrl+P: {str(e)}")
        
        # Método 2: Click en botón de descarga directa
        try:
            print("Buscando botón de descarga directa...")
            download_btn_selectors = [
                {'type': 'css', 'value': "a[href*='.pdf'], button[onclick*='.pdf']"},
                {'type': 'xpath', 'value': "//a[contains(@href,'.pdf')] | //button[contains(@onclick,'.pdf')]"}
            ]
            download_btn = find_element_multiple_methods(driver, download_btn_selectors, attempts=2)
            download_btn.click()
            print("Botón de descarga directa clickeado")
            random_delay()
        except:
            pass
        
        # Verificar descarga
        pdf_path = os.path.join(PDF_DIR, f"{ref}.pdf")
        if verificar_pdf(pdf_path):
            print(f"✅ PDF descargado correctamente: {ref}.pdf")
            return True
        else:
            print(f"⚠️ No se pudo verificar la descarga del PDF: {ref}")
            return False
            
    except Exception as e:
        print(f"❌ Error al intentar descargar PDF: {str(e)}")
        return False

def main():
    # Leer Excel con referencias
    try:
        print("\nLeyendo archivo Excel...")
        df = pd.read_excel(EXCEL_PATH)
        posibles = ['referencia_catastral', 'referencia catastral', 'ref_catastral', 'ref catastral']
        ref_column = next((col for name in posibles for col in df.columns if name in col.lower()), df.columns[0])
        print(f"Usando la columna de referencia: '{ref_column}'")
        print(f"Total de referencias a procesar: {len(df)}")
    except Exception as e:
        print(f"❌ Error leyendo Excel: {e}")
        exit(1)

    # Configuración de Chrome
    print("\nConfigurando navegador...")
    options = webdriver.ChromeOptions()
    
    # Configuración para parecer más humano y evitar detección
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    options.add_argument("--start-maximized")
    options.add_argument("--disable-infobars")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-notifications")
    options.add_argument("--disable-popup-blocking")
    options.add_argument(f"user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/90.0.4430.212 Safari/537.36")
    
    # Preferencias de descarga
    prefs = {
        "download.default_directory": PDF_DIR,
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "plugins.always_open_pdf_externally": True,
        "profile.default_content_settings.popups": 0,
        "profile.content_settings.exceptions.automatic_downloads.*.setting": 1
    }
    options.add_experimental_option("prefs", prefs)

    # Inicializar WebDriver
    try:
        print("Inicializando WebDriver...")
        driver = webdriver.Chrome(
            service=Service(ChromeDriverManager().install()),
            options=options
        )
        driver.set_window_size(1366, 768)
        wait = WebDriverWait(driver, LOAD_PAGE_DELAY)
        actions = ActionChains(driver)
    except Exception as e:
        print(f"❌ Error al inicializar WebDriver: {e}")
        exit(1)

    # Iniciar sesión
    print("\n=== INICIANDO SESIÓN ===")
    if not cargar_cookies(driver):
        if not login_manual_con_captcha(driver, wait):
            print("❌ No se pudo iniciar sesión, terminando ejecución")
            driver.quit()
            exit(1)

    # Resultados
    resultados = {
        'total': len(df),
        'exitosos': 0,
        'fallidos': 0,
        'referencias_fallidas': []
    }

    # Procesar cada referencia
    print("\n=== INICIANDO PROCESAMIENTO ===")
    for idx, row in df.iterrows():
        ref = str(row.get(ref_column, '')).strip()
        if not ref or ref.lower() == 'nan':
            continue
        
        print(f"\n=== Procesando referencia {idx + 1}/{len(df)}: {ref} ===")
        
        try:
            # Navegar a página de búsqueda
            print("Cargando página de búsqueda...")
            search_url = "https://www.vur.gov.co/portal/pages/vur/inicio.jsf?url=%2Fportal%2FPantallasVUR%2F%23%2F%3Ftipo%3DdatosBasicosTierras"
            driver.get(search_url)
            random_delay()
            
            # Verificar protección anti-bot
            if is_anti_bot_page(driver):
                print("⚠️ Se detectó protección anti-bot, requiere intervención manual")
                input("Por favor resuelve manualmente y presiona ENTER para continuar...")
                random_delay()
            
            # Cambiar al iframe correcto
            esperar_y_cambiar_iframe(driver, wait)
            
            # Seleccionar tipo de referencia
            if not seleccionar_referencia_catastral(driver, wait):
                print(f"❌ No se pudo seleccionar 'Referencia Catastral' para {ref}")
                resultados['fallidos'] += 1
                resultados['referencias_fallidas'].append(ref)
                continue
            
            # Ingresar referencia catastral
            print(f"Ingresando referencia: {ref}")
            ref_input_selectors = [
                {'type': 'css', 'value': "input[id*='referenciaCatastral']"},
                {'type': 'xpath', 'value': "//input[contains(@id,'referenciaCatastral')]"},
                {'type': 'style', 'tag': "input", 'style': {
                    'border': '1px solid rgb(204, 204, 204)',
                    'padding': '6px 12px',
                    'height': '34px'
                }}
            ]
            
            ref_input = find_element_multiple_methods(driver, ref_input_selectors)
            ref_input.clear()
            
            # Escribir caracter por caracter para parecer humano
            for char in ref:
                ref_input.send_keys(char)
                time.sleep(random.uniform(0.05, 0.2))
            small_delay()
            
            # Verificar que la referencia se ingresó completamente
            if not ref_input.get_attribute('value') == ref:
                print(f"❌ Error: La referencia no se ingresó correctamente para {ref}")
                resultados['fallidos'] += 1
                resultados['referencias_fallidas'].append(ref)
                continue
                
            # Descargar PDF
            if descargar_pdf(driver, ref):
                resultados['exitosos'] += 1
            else:
                resultados['fallidos'] += 1
                resultados['referencias_fallidas'].append(ref)
            
        except Exception as e:
            print(f"❌ Error procesando referencia {ref}: {str(e)}")
            resultados['fallidos'] += 1
            resultados['referencias_fallidas'].append(ref)
            
            # Intentar recuperar la sesión
            try:
                driver.switch_to.default_content()
                driver.refresh()
                random_delay()
            except:
                pass

    # Cerrar navegador
    driver.quit()

    # Mostrar resumen
    print("\n=== RESUMEN FINAL ===")
    print(f"Total referencias procesadas: {resultados['total']}")
    print(f"Descargas exitosas: {resultados['exitosos']}")
    print(f"Descargas fallidas: {resultados['fallidos']}")
    
    if resultados['fallidos'] > 0:
        print("\nReferencias con errores:")
        for ref in resultados['referencias_fallidas']:
            print(f"- {ref}")
    
    print(f"\nLos PDFs descargados se encuentran en: {PDF_DIR}")

if __name__ == "__main__":
    main()