import sys
sys.path.append('.')
from app import convert_html_to_pdf

# Ruta del archivo HTML de entrada
html_file = 'AAA0131DROM.html'

# Ruta del archivo PDF de salida
output_pdf = 'AAA0131DROM.pdf'

# Convertir HTML a PDF
print(f'Convirtiendo {html_file} a {output_pdf}...')
convert_html_to_pdf(html_file, output_pdf)
print('Conversión completada.')