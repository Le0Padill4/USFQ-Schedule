"""ASGI entry point; configuration is mandatory and stays outside Git."""
import os
from sqlalchemy import create_engine
from api.app import create_app

url=os.environ.get('USFQ_DATABASE_URL','')
origin=os.environ.get('USFQ_ALLOWED_ORIGIN','')
rate_secret=os.environ.get('USFQ_RATE_SECRET','').encode()
if not url.startswith('postgresql+psycopg://'):
    raise RuntimeError('USFQ_DATABASE_URL must be an explicit PostgreSQL URL')
app=create_app(create_engine(url,pool_pre_ping=True,hide_parameters=True),origin,rate_secret)
