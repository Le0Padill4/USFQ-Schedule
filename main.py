"""Entrypoint Vercel; API y frontend se sirven en el mismo origen HTTPS."""
import os

os.environ['USFQ_SERVE_FRONTEND'] = '1'
if os.environ.get('VERCEL_ENV') == 'preview':
    hostname = os.environ.get('VERCEL_URL', '')
    if not hostname.endswith('.vercel.app') or '/' in hostname:
        raise RuntimeError('Preview requiere el hostname HTTPS de Vercel')
    os.environ['USFQ_ALLOWED_ORIGIN'] = 'https://' + hostname

from api.main import app  # noqa: E402,F401
