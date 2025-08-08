import os
import time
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
from selenium.common.exceptions import TimeoutException
from app_selector import seleccionar_referencia_catastral  # Importar función especializada

try:
    from webdriver_manager.chrome import ChromeDriverManager
except ImportError:
    print("ERROR: webdriver-manager no está instalado. Usa 'pip install webdriver-manager'")
    exit(1)

# Configuración de rutas
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
EXCEL_PATH = os.path.join(BASE_DIR, "DATA VUR.xlsx")
PDF_DIR = os.path.join(BASE_DIR, "pdfs_descargados")
COOKIES_FILE = os.path.join(BASE_DIR, "cookies.pkl")
os.makedirs(PDF_DIR, exist_ok=True)

def verificar_pdf(ruta_pdf):
    return os.path.exists(ruta_pdf) and os.path.getsize(ruta_pdf) > 1000

# Leer Excel
try:
    df = pd.read_excel(EXCEL_PATH)
    posibles = ['referencia_catastral', 'referencia catastral', 'ref_catastral', 'ref catastral']
    ref_column = next((col for name in posibles for col in df.columns if name in col.lower()), df.columns[0])
    print(f"Usando la columna de referencia: {ref_column}")
except Exception as e:
    print(f"Error leyendo Excel: {e}")
    exit(1)

# Configuración de Selenium
options = webdriver.ChromeOptions()
prefs = {
    "download.default_directory": PDF_DIR,
    "download.prompt_for_download": False,
    "download.directory_upgrade": True,
    "plugins.always_open_pdf_externally": True,
}
options.add_experimental_option("prefs", prefs)
options.add_experimental_option("excludeSwitches", ["enable-automation"])
options.add_experimental_option("useAutomationExtension", False)

# Inicializar WebDriver
driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
driver.set_window_size(1296, 696)
wait = WebDriverWait(driver, 20)
actions = ActionChains(driver)

def guardar_cookies():
    with open(COOKIES_FILE, 'wb') as file:
        pickle.dump(driver.get_cookies(), file)

def cargar_cookies():
    if not os.path.exists(COOKIES_FILE):
        return False
    driver.get("https://www.vur.gov.co")
    with open(COOKIES_FILE, 'rb') as file:
        cookies = pickle.load(file)
        for cookie in cookies:
            driver.add_cookie(cookie)
    driver.get("https://www.vur.gov.co")
    return True

def esperar_y_cambiar_iframe():
    max_intentos = 5  # Aumentamos el número de intentos
    tiempo_espera_base = 3  # Tiempo base de espera entre intentos
    
    for intento in range(max_intentos):
        try:
            tiempo_espera = tiempo_espera_base * (intento + 1)  # Espera progresiva
            print(f"Intento {intento + 1} de {max_intentos} para cambiar al iframe (espera: {tiempo_espera}s)...")
            
            # Verificar si la página está cargada completamente
            try:
                WebDriverWait(driver, 30).until(
                    lambda d: d.execute_script('return document.readyState') == 'complete'
                )
                print("✓ Página cargada completamente")
            except TimeoutException:
                print("⚠️ Tiempo de espera excedido esperando que la página cargue completamente")
                # Continuamos de todos modos
            
            # Primero volvemos al contexto principal
            driver.switch_to.default_content()
            time.sleep(tiempo_espera)
            
            # Verificar si hay algún diálogo o alerta que pueda estar bloqueando
            try:
                alert = driver.switch_to.alert
                alert_text = alert.text
                print(f"⚠️ Alerta detectada: {alert_text}")
                alert.accept()
                print("✓ Alerta aceptada")
            except:
                pass  # No hay alerta, continuamos
            
            # Intentar diferentes estrategias para encontrar el iframe principal
            iframe_encontrado = False
            
            # Estrategia 1: Buscar por XPath específico
            try:
                iframe_principal = WebDriverWait(driver, tiempo_espera).until(
                    EC.presence_of_element_located((By.XPATH, "//iframe[contains(@src,'DatosBasicosTierras')]"))
                )
                driver.switch_to.frame(iframe_principal)
                iframe_encontrado = True
                print("✅ Cambiado al iframe principal (estrategia 1)")
            except Exception as e1:
                print(f"⚠️ Estrategia 1 falló: {str(e1)}")
            
            # Estrategia 2: Buscar por índice si hay iframes
            if not iframe_encontrado:
                try:
                    iframes = driver.find_elements(By.TAG_NAME, "iframe")
                    if iframes:
                        print(f"Encontrados {len(iframes)} iframes en la página")
                        # Intentar con el primer iframe
                        driver.switch_to.frame(iframes[0])
                        iframe_encontrado = True
                        print("✅ Cambiado al primer iframe disponible (estrategia 2)")
                except Exception as e2:
                    print(f"⚠️ Estrategia 2 falló: {str(e2)}")
            
            # Si no encontramos el iframe principal, reintentamos
            if not iframe_encontrado:
                if intento < max_intentos - 1:
                    print(f"⚠️ No se encontró el iframe principal, reintentando en {tiempo_espera}s...")
                    # Refrescar la página si estamos en el último intento
                    if intento == max_intentos - 2:
                        print("⚠️ Refrescando la página como último recurso...")
                        driver.refresh()
                    time.sleep(tiempo_espera)
                    continue
                else:
                    raise Exception("No se pudo encontrar el iframe principal")
            
            # Esperar a que el contenido del iframe cargue
            time.sleep(tiempo_espera)
            
            # Buscar el iframe interno de formulario si existe
            try:
                iframes_internos = driver.find_elements(By.TAG_NAME, "iframe")
                if iframes_internos:
                    print(f"Encontrados {len(iframes_internos)} iframes internos")
                    iframe_interno_encontrado = False
                    
                    # Estrategia 1: Buscar por atributo src
                    for iframe in iframes_internos:
                        try:
                            src = iframe.get_attribute("src")
                            if src and "formulario" in src.lower():
                                driver.switch_to.frame(iframe)
                                iframe_interno_encontrado = True
                                print("✅ Cambiado al iframe interno del formulario (por src)")
                                break
                        except Exception as e_iframe:
                            print(f"⚠️ Error al verificar iframe interno: {str(e_iframe)}")
                    
                    # Estrategia 2: Si no encontramos por src, intentar con el primer iframe
                    if not iframe_interno_encontrado and iframes_internos:
                        try:
                            driver.switch_to.frame(iframes_internos[0])
                            print("✅ Cambiado al primer iframe interno disponible")
                            iframe_interno_encontrado = True
                        except Exception as e_first:
                            print(f"⚠️ Error al cambiar al primer iframe interno: {str(e_first)}")
            except Exception as e_iframes:
                print(f"⚠️ Error al buscar iframes internos: {str(e_iframes)}")
            
            # Verificar si podemos interactuar con elementos clave
            try:
                # Intentar localizar el selector de criterio para confirmar que estamos en el iframe correcto
                WebDriverWait(driver, 5).until(
                    EC.presence_of_element_located((By.ID, "criterio"))
                )
                print("✅ Elemento 'criterio' encontrado, estamos en el iframe correcto")
                return True
            except Exception as e_verify:
                print(f"⚠️ No se pudo verificar el elemento 'criterio': {str(e_verify)}")
                # Si estamos en el último intento, intentamos continuar de todos modos
                if intento == max_intentos - 1:
                    print("⚠️ Continuando de todos modos como último recurso...")
                    return True
            
            # Si llegamos aquí y no hemos retornado, algo falló
            driver.switch_to.default_content()  # Volvemos al contexto principal para reintentar
            time.sleep(tiempo_espera)
            
        except Exception as e:
            print(f"⚠️ Error general en intento {intento + 1}: {str(e)}")
            if intento == max_intentos - 1:
                raise Exception("No se pudo cambiar al iframe después de varios intentos: " + str(e))
            time.sleep(tiempo_espera)
    
    return False

def login_manual_con_captcha():
    print("Iniciando sesión manual. Completa el reCAPTCHA...")
    driver.get("https://www.vur.gov.co/siteminderagent/forms_es-ES/loginsnr.fcc?...")
    wait.until(EC.presence_of_element_located((By.ID, "username"))).send_keys("OVILLANUEVAA")
    wait.until(EC.presence_of_element_located((By.ID, "password"))).send_keys("eSemps23+")

    print("Por favor completa el reCAPTCHA manualmente y presiona ENTER aquí cuando hayas terminado...")
    input()

    try:
        boton = WebDriverWait(driver, 5).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, ".btn-submit"))
        )
        boton.click()
    except:
        print("El botón no estaba presente, quizá ya fue redirigido automáticamente tras el CAPTCHA.")

    # Esperar a que el login se complete
    WebDriverWait(driver, 30).until(lambda d: "loginsnr.fcc" not in d.current_url)
    print("✅ Login exitoso, guardando cookies...")
    guardar_cookies()

# Iniciar sesión
if not cargar_cookies():
    login_manual_con_captcha()
else:
    print("Sesión restaurada desde cookies.")

# Navegar a la página principal
print("\nNavegando a la página principal...")
driver.get("https://www.vur.gov.co/portal/pages/vur/inicio.jsf?url=%2Fportal%2FPantallasVUR%2F%23%2F%3Ftipo%3DdatosBasicosTierras")
time.sleep(3)

# Resultados
resultados = {'total': len(df), 'exitosos': 0, 'fallidos': 0, 'referencias_fallidas': []}

# Procesamiento de referencias
for idx, row in df.iterrows():
    try:
        ref = str(row.get(ref_column, '')).strip()
        if not ref or ref.lower() == 'nan':
            continue
        print(f"\n=== Procesando: {ref} ===")        # Cambiar al iframe y seleccionar el criterio
        esperar_y_cambiar_iframe()
        print("Seleccionando 'Referencia Catastral' usando función especializada...")
        
        # Usar la función especializada para seleccionar Referencia Catastral
        if not seleccionar_referencia_catastral(driver):
            raise Exception("No se pudo seleccionar la opción 'Referencia Catastral'")
        
        time.sleep(1)

        # Insertar la referencia catastral
        print("Insertando referencia catastral...")
        input_ref = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "referenciaCatastral"))
        )
        input_ref.clear()
        input_ref.send_keys(ref)

        # Click en buscar
        WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, ".btn-group:nth-child(9) > .btn"))
        ).click()
        time.sleep(3)

        # Imprimir como PDF
        actions.key_down(Keys.CONTROL).send_keys('p').key_up(Keys.CONTROL).perform()
        time.sleep(2)
        actions.send_keys(Keys.ENTER).perform()
        time.sleep(4)

        # Verificar PDF
        pdf_path = os.path.join(PDF_DIR, f"{ref}.pdf")
        if verificar_pdf(pdf_path):
            print(f"✅ PDF guardado: {ref}.pdf")
            resultados['exitosos'] += 1
        else:
            print(f"⚠️ Fallo al guardar PDF de {ref}")
            resultados['fallidos'] += 1
            resultados['referencias_fallidas'].append(ref)

    except Exception as e:
        print(f"❌ Error procesando {ref}: {str(e)}")
        resultados['fallidos'] += 1
        resultados['referencias_fallidas'].append(ref)
        # Intentar recargar la página si hay error
        driver.get("https://www.vur.gov.co/portal/pages/vur/inicio.jsf?url=%2Fportal%2FPantallasVUR%2F%23%2F%3Ftipo%3DdatosBasicosTierras")
        time.sleep(3)

driver.quit()

# Mostrar resumen
print("\n=== RESUMEN ===")
print(f"Total: {resultados['total']}")
print(f"Exitosos: {resultados['exitosos']}")
print(f"Fallidos: {resultados['fallidos']}")
if resultados['fallidos']:
    print("Referencias fallidas:")
    for ref in resultados['referencias_fallidas']:
        print(f"- {ref}")
print(f"PDFs guardados en: {PDF_DIR}")
