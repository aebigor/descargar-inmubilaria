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

def descargar_pdf(driver, ref):
    """Intenta descargar el PDF para una referencia dada"""
    try:
        # Localizar botón de impresión/búsqueda
        print("Buscando botón para generar PDF...")
        btn_selectors = [
            {'type': 'css', 'value': "body > div.wrapper.ng-scope > div > div:nth-child(3) > div.panel-body > table > tbody > tr > td:nth-child(1) > a"},
            {'type': 'xpath', 'value': "/html/body/div[1]/div/div[3]/div[2]/table/tbody/tr/td[1]/a"}
        ]
        boton = find_element_multiple_methods(driver, btn_selectors)
        
        # Scroll y click
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", boton)
        small_delay()
        boton.click()
        print("Botón de búsqueda/impresión clickeado")
        time.sleep(30)

        # Hacer clic en el botón 'Buscar Inmueble'
        try:
            # Volver al contenido principal antes de buscar el botón
            driver.switch_to.default_content()
            # Esperar a que el botón esté disponible
            WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, "body > div.wrapper.ng-scope > div > div.panel.panel-primary.panel-botones > div > div > div > button:nth-child(3)"))
            )
            btn_buscar = driver.find_element(By.CSS_SELECTOR, "body > div.wrapper.ng-scope > div > div.panel.panel-primary.panel-botones > div > div > div > button:nth-child(3)")
            btn_buscar.click()
            print("✅ Botón 'Buscar Inmueble' clickeado exitosamente")
            # Esperar a que la página procese el click
            time.sleep(2)
        except Exception as e:
            print(f"⚠️ Error al hacer clic en el botón 'Buscar Inmueble': {str(e)}")
            return False

        return True
    except Exception as e:
        print(f"Error durante el proceso de descarga: {str(e)}")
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
    """
    Función simplificada para seleccionar 'Referencia Catastral' usando solo el método JS que funciona
    y hacer click en el botón 'Buscar inmueble'
    """
    try:
        # Método JS que funciona
        driver.execute_script("""
            const select = document.querySelector('#criterio');
            select.value = '3';
            Array.from(select.options).forEach(option => {
                if (option.value === '3') {
                    option.selected = true;
                }
            });
            
            // Disparar eventos necesarios
            ['change', 'click'].forEach(eventName => {
                select.dispatchEvent(new Event(eventName, {
                    bubbles: true,
                    cancelable: true
                }));
            });
            
            // Hacer click en el botón Buscar inmueble
            // Verificar que el campo de referencia esté lleno
            const refInput = document.querySelector('input[id*="referenciaCatastral"]');
            if (refInput && refInput.value) {
                // Hacer click en el botón Buscar inmueble
                const buscarBtn = document.querySelector('button.btn.btn-danger[ng-click="buscarInmueble()"]');
                let intentos = 0;
                const maxIntentos = 3;
                while (intentos < maxIntentos) {
                    if (buscarBtn && refInput.value.trim()) {
                        buscarBtn.click();
                        // Esperar a que la página cargue
                        await new Promise(resolve => setTimeout(resolve, 2000));
                        // Verificar si el botón sigue presente
                        const botonActualizado = document.querySelector('button.btn.btn-danger[ng-click="buscarInmueble()"]');
                        if (!botonActualizado || !document.querySelector('button.btn.btn-danger[ng-click="buscarInmueble()"]')) {
                             console.log('Botón Buscar inmueble presionado correctamente');
                             break;
                        }
                        console.log('Reintento #' + (intentos + 1) + ' para presionar el botón');
                        intentos++;
                    } else {
                        console.error('No se pudo presionar el botón Buscar inmueble: campo de referencia vacío o botón no encontrado');
                        break;
                    }
                }
            }
        """)
        
        time.sleep(1)
        return True
        
    except Exception as e:
        print(f"❌ Error al seleccionar Referencia Catastral: {str(e)}")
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
            {'type': 'css', 'value': "body > div.wrapper.ng-scope > div > div:nth-child(3) > div.panel-body > table > tbody > tr > td:nth-child(1) > a"},
            {'type': 'xpath', 'value': "/html/body/div[1]/div/div[3]/div[2]/table/tbody/tr/td[1]/a"}
        ]
        boton = find_element_multiple_methods(driver, btn_selectors)
        
        # Scroll y click
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", boton)
        small_delay()
        boton.click()
        print("Botón de búsqueda/impresión clickeado")
        time.sleep(30)

        # Hacer clic en el botón 'Buscar Inmueble'
        try:
            # Volver al contenido principal antes de buscar el botón
            driver.switch_to.default_content()
            # Esperar a que el botón esté disponible
            WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, "body > div.wrapper.ng-scope > div > div.panel.panel-primary.panel-botones > div > div > div > button:nth-child(3)"))
            )
            btn_buscar = driver.find_element(By.CSS_SELECTOR, "body > div.wrapper.ng-scope > div > div.panel.panel-primary.panel-botones > div > div > div > button:nth-child(3)")
            btn_buscar.click()
            print("✅ Botón 'Buscar Inmueble' clickeado exitosamente")
            # Esperar a que la página procese el click
            time.sleep(2)
        except Exception as e:
            print(f"⚠️ Error al hacer clic en el botón 'Buscar Inmueble': {str(e)}")
            return False

        return True
    except Exception as e:
        print(f"Error durante el proceso de descarga: {str(e)}")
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
    """
    Función simplificada para seleccionar 'Referencia Catastral' usando solo el método JS que funciona
    y hacer click en el botón 'Buscar inmueble'
    """
    try:
        # Método JS que funciona
        driver.execute_script("""
            const select = document.querySelector('#criterio');
            select.value = '3';
            Array.from(select.options).forEach(option => {
                if (option.value === '3') {
                    option.selected = true;
                }
            });
            
            // Disparar eventos necesarios
            ['change', 'click'].forEach(eventName => {
                select.dispatchEvent(new Event(eventName, {
                    bubbles: true,
                    cancelable: true
                }));
            });
            
            // Hacer click en el botón Buscar inmueble
            // Verificar que el campo de referencia esté lleno
            const refInput = document.querySelector('input[id*="referenciaCatastral"]');
            if (refInput && refInput.value) {
                // Hacer click en el botón Buscar inmueble
                const buscarBtn = document.querySelector('button.btn.btn-danger[ng-click="buscarInmueble()"]');
                let intentos = 0;
                const maxIntentos = 3;
                while (intentos < maxIntentos) {
                    if (buscarBtn && refInput.value.trim()) {
                        buscarBtn.click();
                        // Esperar a que la página cargue
                        await new Promise(resolve => setTimeout(resolve, 2000));
                        // Verificar si el botón sigue presente
                        const botonActualizado = document.querySelector('button.btn.btn-danger[ng-click="buscarInmueble()"]');
                        if (!botonActualizado || !document.querySelector('button.btn.btn-danger[ng-click="buscarInmueble()"]')) {
                             console.log('Botón Buscar inmueble presionado correctamente');
                             break;
                        }
                        console.log('Reintento #' + (intentos + 1) + ' para presionar el botón');
                        intentos++;
                    } else {
                        console.error('No se pudo presionar el botón Buscar inmueble: campo de referencia vacío o botón no encontrado');
                        break;
                    }
                }
            }
        """)
        
        time.sleep(1)
        return True
        
    except Exception as e:
        print(f"❌ Error al seleccionar Referencia Catastral: {str(e)}")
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
            {'type': 'css', 'value': "body > div.wrapper.ng-scope > div > div:nth-child(3) > div.panel-body > table > tbody > tr > td:nth-child(1) > a"},
            {'type': 'xpath', 'value': "/html/body/div[1]/div/div[3]/div[2]/table/tbody/tr/td[1]/a"}
        ]
        boton = find_element_multiple_methods(driver, btn_selectors)
        
        # Scroll y click
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", boton)
        small_delay()
        boton.click()
        print("Botón de búsqueda/impresión clickeado")
        time.sleep(30)

        # Conversión directa de HTML a PDF
        print("Convirtiendo HTML a PDF...")
        try:
            import pdfkit
            from bs4 import BeautifulSoup
            # Configurar pdfkit con wkhtmltopdf
            config = pdfkit.configuration(wkhtmltopdf='C:/Program Files/wkhtmltopdf/bin/wkhtmltopdf.exe')
            # Obtener HTML de la página sin duplicados
            html_content = driver.execute_script("""
                const elements = Array.from(document.body.querySelectorAll('table, div, span, p'));
                return document.body.innerHTML;
            """)
            # Opciones para replicar exactamente el PDF de referencia
            options = {
                'page-size': 'A4',
                'margin-top': '0.5in',
                'margin-right': '0.5in',
                'margin-bottom': '0.5in',
                'margin-left': '0.5in',
                'encoding': 'UTF-8',
                'quiet': '',
                'enable-local-file-access': '',
                'load-error-handling': 'ignore',
                'load-media-error-handling': 'ignore',
                'custom-header': [('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36')],
                'javascript-delay': '1000',
                'no-stop-slow-scripts': '',
                'disable-smart-shrinking': '',
                'print-media-type': '',
                'zoom': '1.0',
                'dpi': '300',
                'image-dpi': '300',
                'image-quality': '100'
            }
            
            # Estilos CSS para replicar exactamente el PDF de referencia
            css = '''
            @font-face {
                font-family: 'Skia';
                src: local('Skia');
            }
            * {
                box-sizing: border-box;
                margin: 0;
                padding: 0;
            }
            body {
                font-family: Arial, Helvetica, sans-serif;
                font-size: 10pt;
                line-height: 1.4;
                color: #000000;
                background-color: #ffffff;
                padding: 10px;
            }
            h1, h2, h3 {
                color: #000000;
                margin: 0.8em 0 0.4em;
                font-weight: bold;
                font-family: Arial, Helvetica, sans-serif;
            }
            h1 {
                font-size: 14pt;
            }
            h2 {
                font-size: 12pt;
            }
            h3 {
                font-size: 11pt;
            }
            table {
                width: 100%;
                border-collapse: collapse;
                margin: 10px 0;
                border: 1px solid #000000;
            }
            th, td {
                padding: 6px;
                border: 1px solid #000000;
                text-align: left;
                font-size: 9pt;
            }
            th {
                background-color: #f2f2f2;
                font-weight: bold;
            }
            tr:nth-child(even) {
                background-color: #f9f9f9;
            }
            .header {
                border-bottom: 1px solid #000000;
                padding-bottom: 5px;
                margin-bottom: 10px;
                text-align: center;
            }
            .footer {
                border-top: 1px solid #000000;
                padding-top: 5px;
                margin-top: 10px;
                text-align: center;
                font-size: 8pt;
            }
            /* Estilos específicos para VUR */
            .vur-header {
                text-align: center;
                margin-bottom: 15px;
            }
            .vur-title {
                font-weight: bold;
                font-size: 12pt;
                text-transform: uppercase;
            }
            .vur-subtitle {
                font-size: 10pt;
                margin-top: 5px;
            }
            .vur-section {
                margin: 15px 0;
                padding: 5px;
                border: 1px solid #cccccc;
            }
            .vur-section-title {
                font-weight: bold;
                background-color: #f2f2f2;
                padding: 3px;
                margin-bottom: 5px;
            }
            .vur-data-row {
                display: flex;
                margin-bottom: 3px;
            }
            .vur-data-label {
                font-weight: bold;
                width: 40%;
            }
            .vur-data-value {
                width: 60%;
            }
            '''
            # Preparar el HTML con estructura mejorada para VUR
            # Obtener el contenido completo de la página
            original_content = driver.execute_script("return document.documentElement.outerHTML")
            
            # Extraer solo el contenido relevante usando BeautifulSoup
            try:
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(original_content, 'html.parser')
                
                # Extraer información relevante (tablas, datos principales)
                main_content = driver.execute_script("""
                    const elements = Array.from(document.body.querySelectorAll('*'));
                    return elements.map(el => el.outerHTML).join('');
                """) 
                
                # Buscar tablas y elementos importantes
                tables = soup.find_all('table')
                for table in tables:
                    main_content += str(table)
                
                # Buscar información de la referencia catastral
                ref_info = ""
                ref_elements = soup.find_all(['div', 'span', 'p'], text=lambda text: text and 'catastral' in text.lower())
                for elem in ref_elements:
                    ref_info += f"<div>{elem.text}</div>"
                
                # Si no se encontró contenido, usar el original
                if not main_content:
                    # Extraer el contenido principal incluyendo todos los elementos visibles
                    main_content = driver.execute_script("""
                        const elements = Array.from(document.body.querySelectorAll('table, div, span, p'));
                        return elements.map(el => el.outerHTML).join('');
                    """) 
                    driver.execute_script("""
                        const elements = Array.from(document.body.querySelectorAll('*'));
                        return elements.map(el => el.outerHTML).join('');
                    """)
            except Exception as e:
                print(f"Error al procesar HTML: {str(e)}")
                main_content = driver.execute_script("""
                    const elements = Array.from(document.body.querySelectorAll('*'));
                    return elements.map(el => el.outerHTML).join('');
                """)
                original_content
            
            # Usar el HTML original con estilos
            structured_html = f'''
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <title>{ref} - VUR</title>
                <style>{css}</style>
            </head>
            <body>
                {original_content}
            </body>
            </html>
            '''
            
            # Capturar todo el contenido HTML visible
            html_content = driver.execute_script("""
                const elements = Array.from(document.body.querySelectorAll('*'));
                return elements.map(el => el.outerHTML).join('');
            """)

            # Guardar HTML primero
            html_path = os.path.join(PDF_DIR, f'{ref}.html')
            with open(html_path, 'w', encoding='utf-8') as f:
                f.write(structured_html)
            print(f"HTML guardado exitosamente en {html_path}")
            
            # Convertir a PDF
            pdfkit.from_string(structured_html, f'{PDF_DIR}/{ref}.pdf', configuration=config, options=options)
            print(f"PDF generado exitosamente para {ref}")
            # Verificar si el PDF se creó correctamente
            if verificar_pdf(f'{PDF_DIR}/{ref}.pdf'):
                return True
            else:
                print("Error: El PDF generado está vacío o es inválido")
                return False
        except Exception as e:
            print(f"Error al convertir HTML a PDF: {str(e)}")
        
        # Mtodo 3: Guardar como PDF en el navegador
        print("Intentando guardar como PDF...")
        actions.key_down(Keys.CONTROL).send_keys('s').key_up(Keys.CONTROL).perform()
        time.sleep(5)
        
        # Método 4: Guardar página completa como HTML
        try:
            print("Intentando guardar como HTML...")
            html_path = os.path.join(PDF_DIR, f'{ref}.html')
            with open(html_path, 'w', encoding='utf-8') as f:
                f.write(driver.page_source)
            print(f"HTML guardado exitosamente en {html_path}")
            if os.path.exists(html_path) and os.path.getsize(html_path) > 1000:
                return True
            else:
                print("Error: El archivo HTML está vacío o es inválido")
                return False
        except Exception as e:
            print(f"Error al guardar HTML: {str(e)}")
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
            search_url = "https://www.vur.gov.co/portal/pages/vur/inicio.jsf?url=%2Fportal%2FPantallasVUR%2F%23%2F%3Dtipo%3DdatosBasicosTierras"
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
            
            # Esperar a que la referencia se ingrese completamente
            time.sleep(1)
            
            # Verificar que el campo no esté vacío
            if not ref_input.get_attribute('value'):
                print(f"❌ No se pudo ingresar la referencia {ref}")
                resultados['fallidos'] += 1
                resultados['referencias_fallidas'].append(ref)
                continue
                
            small_delay()
            
            print("Presionando botón 'Buscar inmueble'...")
            # Descargar PDF
            # Presionar botón Buscar Inmueble primero
            buscarBtn = driver.find_element(By.CSS_SELECTOR, 'button.btn.btn-danger[ng-click="buscarInmueble()"]')
            buscarBtn.click()
            time.sleep(3)  # Esperar a que se complete la búsqueda
            
            if descargar_pdf(driver, ref):
                resultados['exitosos'] += 1
            else:
                resultados['fallidos'] += 1
                resultados['referencias_fallidas'].append(ref)
                
            
            # Presionar botón Buscar Inmueble nuevamente    
            buscarBtn = driver.find_element(By.CSS_SELECTOR, 'button.btn.btn-danger[ng-click="buscarInmueble()"]')
            buscarBtn.click()
            time.sleep(3)
            
            try:
                import pdfkit
                from bs4 import BeautifulSoup
                config = pdfkit.configuration(wkhtmltopdf='C:/Program Files/wkhtmltopdf/bin/wkhtmltopdf.exe')
                html_content = driver.execute_script("return document.body.innerHTML;")
                options = {
                    'page-size': 'A4',
                    'margin-top': '0.5in',
                    'margin-right': '0.5in',
                    'margin-bottom': '0.5in',
                    'margin-left': '0.5in',
                    'encoding': 'UTF-8',
                    'quiet': '',
                    'enable-local-file-access': '',
                    'load-error-handling': 'ignore',
                    'load-media-error-handling': 'ignore',
                    'custom-header': [('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36')],
                    'javascript-delay': '1000',
                    'no-stop-slow-scripts': '',
                    'disable-smart-shrinking': '',
                    'print-media-type': '',
                    'zoom': '1.0',
                    'dpi': '300',
                    'image-dpi': '300',
                    'image-quality': '100'
                }
                pdfkit.from_string(html_content, os.path.join(PDF_DIR, f'{ref}.pdf'), options=options, configuration=config)
                print("PDF generado exitosamente")
            except Exception as e:
                print(f"Error al convertir HTML a PDF: {str(e)}")
            
            buscarBtn = driver.find_element(By.CSS_SELECTOR, 'button.btn.btn-danger[ng-click="buscarInmueble()"]')
            buscarBtn.click()
            time.sleep(3)
            
            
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

import pdfkit
from bs4 import BeautifulSoup

def convert_html_to_pdf(html_file, output_pdf):
    # Read HTML file
    with open(html_file, 'r', encoding='utf-8') as file:
        html_content = file.read()

    # Parse HTML and extract relevant content
    soup = BeautifulSoup(html_content, 'html.parser')
    main_content = soup.find('div', {'class': 'panel-body'})

    # Configure PDF options
    options = {
        'page-size': 'A4',
        'margin-top': '0.5in',
        'margin-right': '0.5in',
        'margin-bottom': '0.5in',
        'margin-left': '0.5in',
        'encoding': 'UTF-8',
        'quiet': ''
    }

    # Specify the path to wkhtmltopdf executable
    config = pdfkit.configuration(wkhtmltopdf=r'C:\Program Files\wkhtmltopdf\bin\wkhtmltopdf.exe')

    # Convert to PDF
    pdfkit.from_string(str(main_content), output_pdf, options=options, configuration=config)

if __name__ == "__main__":
    main()