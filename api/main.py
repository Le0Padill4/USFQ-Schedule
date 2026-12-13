"""ASGI entry point; configuration is mandatory and stays outside Git."""
import os

from api.app import create_app
from api.entorno import detectar, motor
from api.observabilidad import configurar, registrar

configurar(os.environ.get("USFQ_LOG_LEVEL", "INFO"))
entorno = detectar()
origin = os.environ.get('USFQ_ALLOWED_ORIGIN', '')
rate_secret = os.environ.get('USFQ_RATE_SECRET', '').encode()
app = create_app(
    motor(entorno), origin, rate_secret, vercel_proxy=entorno.serverless,
    catalog_source=os.environ.get('USFQ_CATALOG_MODE', 'authorized'),
    academic_term=os.environ.get('USFQ_ACADEMIC_TERM', '202620'),
    environment=entorno.nombre, read_only=entorno.solo_lectura,
    cron_secret=os.environ.get('CRON_SECRET', ''),
)
registrar("arranque", entorno=entorno.nombre, solo_lectura=entorno.solo_lectura)

# Optional same-origin frontend for local or private integration.
if os.environ.get('USFQ_SERVE_FRONTEND') == '1':
    from pathlib import Path
    from fastapi.responses import Response
    from fastapi import HTTPException
    from fastapi.staticfiles import StaticFiles
    @app.get('/config.js')
    def frontend_config():
        return Response('window.USFQ_CONFIG={apiBase:"",modo:"produccion"};',media_type='application/javascript')
    @app.get('/data/{fixture:path}', include_in_schema=False)
    def no_static_catalog(fixture: str):
        raise HTTPException(404)
    app.mount('/',StaticFiles(directory=Path(__file__).resolve().parent.parent/'public',html=True),name='frontend')
