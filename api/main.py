"""ASGI entry point; configuration is mandatory and stays outside Git."""
import os
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool
from api.app import create_app

url=os.environ.get('USFQ_DATABASE_URL','')
origin=os.environ.get('USFQ_ALLOWED_ORIGIN','')
rate_secret=os.environ.get('USFQ_RATE_SECRET','').encode()
if not url.startswith('postgresql+psycopg://'):
    raise RuntimeError('USFQ_DATABASE_URL must be an explicit PostgreSQL URL')
on_vercel=os.environ.get('VERCEL') == '1'
options={'poolclass':NullPool} if on_vercel else {'pool_pre_ping':True}
app=create_app(create_engine(url,hide_parameters=True,**options),origin,rate_secret,vercel_proxy=on_vercel)

# Optional same-origin frontend for local or private integration.
if os.environ.get('USFQ_SERVE_FRONTEND') == '1':
    from pathlib import Path
    from fastapi.responses import Response
    from fastapi.staticfiles import StaticFiles
    @app.get('/config.js')
    def frontend_config():
        return Response('window.USFQ_CONFIG={apiBase:"",modo:"produccion"};',media_type='application/javascript')
    app.mount('/',StaticFiles(directory=Path(__file__).resolve().parent.parent/'public',html=True),name='frontend')
