# Automatización de Consultas VUR y Descarga de PDFs

## Descripción
Este script automatiza el proceso de consulta de referencias catastrales en el portal VUR (Ventanilla Única de Registro) y la descarga de los PDFs correspondientes mediante la simulación de la acción Ctrl+P.

## Requisitos
- Python 3.6 o superior
- Navegador Chrome
- Perfil de Chrome configurado
- Bibliotecas Python: selenium, pandas, openpyxl, webdriver-manager

## Instalación de dependencias
```
pip install selenium pandas openpyxl webdriver-manager
```

## Solución de problemas comunes

### Error de versión de ChromeDriver
El script ahora utiliza webdriver-manager para descargar automáticamente la versión correcta de ChromeDriver compatible con tu versión de Chrome instalada.

### Captcha
El script pausa en el captcha para que puedas resolverlo manualmente. Cuando aparezca el captcha:
1. Resuelve el captcha manualmente
2. El script continuará automáticamente después de detectar que el captcha ha sido resuelto

## Estructura del archivo Excel
El script está configurado para leer un archivo Excel llamado "DATA VUR.xlsx" que debe contener una columna con las referencias catastrales a consultar. El script intentará identificar automáticamente la columna que contiene las referencias catastrales basándose en nombres comunes como:
- referencia_catastral
- referencia catastral
- ref_catastral
- ref catastral
- referencia
- catastral

Si no encuentra ninguna columna con estos nombres, utilizará la primera columna del Excel.

## Configuración del navegador
El script utiliza un perfil específico de Chrome para mantener la sesión y configuraciones. Asegúrese de que la ruta al perfil de usuario sea correcta:
```python
user_data_dir = r"C:\Users\santiago.basto\AppData\Local\Google\Chrome\User Data\Automation"
```

## Funcionamiento
1. El script lee el archivo Excel con las referencias catastrales
2. Inicia sesión en el portal VUR
3. Para cada referencia catastral:
   - Navega a la sección de Consultas Jurídicas
   - Selecciona "Datos básicos del inmueble"
   - Busca por Referencia Catastral
   - Simula Ctrl+P para imprimir/guardar como PDF
   - Verifica que el PDF se haya guardado correctamente

## Manejo de errores
El script incluye manejo de errores para:
- Referencias catastrales inválidas o vacías
- Fallos en la navegación
- Problemas al guardar los PDFs

## Resultados
Al finalizar, el script mostrará un resumen con:
- Total de referencias procesadas
- Referencias exitosas
- Referencias fallidas (con lista detallada)

Los PDFs se guardan en la carpeta "pdfs_descargados" dentro del directorio del script.

## Notas importantes
- Es posible que necesite ajustar los tiempos de espera (time.sleep) según la velocidad de su conexión
- La funcionalidad de guardar PDFs depende de la configuración de su sistema y navegador
- Asegúrese de tener configurada una impresora virtual PDF en su sistema