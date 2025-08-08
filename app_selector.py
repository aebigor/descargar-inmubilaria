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

try:
    from webdriver_manager.chrome import ChromeDriverManager
except ImportError:
    print("ERROR: webdriver-manager no está instalado. Usa 'pip install webdriver-manager'")
    exit(1)

def seleccionar_referencia_catastral(driver, wait, ref=None):
    """
    Función especializada para seleccionar la opción 'Referencia Catastral' en el select
    con soporte específico para Angular
    """
    try:
        # Esperar que el elemento esté presente y clickeable
        select_element = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.ID, "criterio"))
        )
        
        # Método 1: Usando JavaScript con manejo específico de Angular
        driver.execute_script("""
            const select = document.querySelector('#criterio');
            
            # Asegurar visibilidad
            select.style.opacity = '1';
            select.style.visibility = 'visible';
            select.style.display = 'block';
            select.removeAttribute('disabled');
            
            # Establecer el valor y seleccionar la opción
            select.value = '3';
            Array.from(select.options).forEach(option => {
                if (option.value === '3') {
                    option.selected = true;
                }
            });
            
            # Actualizar el modelo de Angular
            const scope = angular.element(select).scope();
            if (scope && scope.datosFormulario) {
                scope.datosFormulario.parametroBusqueda = {
                    id: 3,
                    nombre: 'Referencia Catastral'
                };
                if (scope.tipoConsulta) {
                    scope.tipoConsulta(scope.datosFormulario.parametroBusqueda);
                }
                scope.$apply();
            }
            
            # Disparar todos los eventos necesarios
            ['mousedown', 'mouseover', 'mouseup', 'click', 'focus', 'change', 'blur'].forEach(eventName => {
                select.dispatchEvent(new Event(eventName, {
                    bubbles: true,
                    cancelable: true
                }));
            });
        """)
        
        time.sleep(1)
        
        # Método 2: Click directo y teclado como respaldo
        try:
            select_element.click()
            time.sleep(0.5)
            select = Select(select_element)
            select.select_by_value('3')
        except Exception as select_error:
            print(f"Advertencia con interacción directa: {str(select_error)}")
            try:
                # Intento con teclado
                select_element.click()
                time.sleep(0.5)
                for _ in range(2):  # La opción está en la tercera posición
                    ActionChains(driver).send_keys(Keys.ARROW_DOWN).perform()
                    time.sleep(0.3)
                ActionChains(driver).send_keys(Keys.ENTER).perform()
            except Exception as keyboard_error:
                print(f"Advertencia con teclado: {str(keyboard_error)}")
        
        # Verificación final
        time.sleep(1)
        value = driver.execute_script("return document.querySelector('#criterio').value")
        if value != '3':
            raise Exception("La selección no se mantuvo")
            
        # Esperar que el panel de selección esté completamente cargado
        WebDriverWait(driver, 10).until(
            EC.visibility_of_element_located((By.XPATH, "/html/body/div[1]/div/div[2]"))
        )
        
        # Verificar que el panel de Referencia Catastral está visible
        panel_ref_catastral = WebDriverWait(driver, 5).until(
            EC.visibility_of_element_located((By.CSS_SELECTOR, 
                "div.panel[ng-show='controlPantalla.referenciaCatastral']"))
        )
        
        # Si se proporciona una referencia, ingresarla después de seleccionar el criterio
        # Primero seleccionar el criterio
        select_element = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.ID, "criterio"))
        )
        select_element.click()
        time.sleep(0.5)
        select = Select(select_element)
        select.select_by_value('3')
        time.sleep(1)
        
        # Luego ingresar la referencia si está presente
        if ref:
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
            time.sleep(0.5)
            
            # Verificar que la referencia se ingresó completamente
            if not ref_input.get_attribute('value') == ref:
                raise Exception(f"La referencia no se ingresó correctamente: {ref}")
            
            # Esperar a que el campo esté completamente lleno
            wait.until(lambda d: ref_input.get_attribute('value') == ref)
            
            # Verificar que el campo de referencia está completamente lleno
            wait.until(lambda d: ref_input.get_attribute('value') == ref)
            time.sleep(1)

            # Buscar y presionar el botón de generar PDF después de ingresar la referencia
            pdf_button_selectors = [
                {'type': 'xpath', 'value': "/html/body/div[1]/div/div[2]/div[2]/div[8]/button"},
                {'type': 'css', 'value': "button[ng-click*='generarPDF']"}
            ]
            pdf_button = find_element_multiple_methods(driver, pdf_button_selectors)
            pdf_button.click()
            time.sleep(2)
            
        return True
        
    except Exception as e:
        print(f"❌ Error al seleccionar Referencia Catastral: {str(e)}")
        return False

# Ejemplo de uso:
def procesar_referencia(driver, wait, ref):
    try:
        # Cambiar al iframe y seleccionar el criterio
        driver.switch_to.default_content()
        time.sleep(1)
        
        # Encontrar y cambiar al iframe correcto
        iframe = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, "//iframe[contains(@src,'DatosBasicosTierras')]"))
        )
        driver.switch_to.frame(iframe)
        
        # Intentar seleccionar Referencia Catastral
        if not seleccionar_referencia_catastral(driver):
            raise Exception("No se pudo seleccionar 'Referencia Catastral'")
        
        # Continuar con el resto del proceso...
        
    except Exception as e:
        print(f"Error procesando referencia {ref}: {str(e)}")
        return False
    
    return True
