"""Import two local catalog JSON files (synthetic by default), without printing their contents."""
import argparse
import json
import os
from sqlalchemy import create_engine
from persistence.catalog_import import import_catalog, InvalidCatalog

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--mallas',required=True); p.add_argument('--oferta',required=True)
    p.add_argument('--expected-offerings',type=int,required=True)
    p.add_argument('--expected-courses',required=True,help='JSON: carrera a cantidad esperada')
    p.add_argument('--docentes-autorizados',action='store_true',help='catálogo funcional autorizado: acepta los nombres de docentes publicados (nunca correos ni identificadores)')
    p.add_argument('--catalog-mode',choices=('authorized','synthetic'),default='synthetic')
    args=p.parse_args()
    url=os.environ.get('USFQ_DATABASE_URL','')
    if not url.startswith('postgresql+psycopg://'): p.error('USFQ_DATABASE_URL debe indicar PostgreSQL explícitamente')
    try:
        with open(args.mallas,encoding='utf8') as f: mallas=json.load(f)
        with open(args.oferta,encoding='utf8') as f: oferta=json.load(f)
        engine=create_engine(url, hide_parameters=True)
        try: snapshot=import_catalog(engine,mallas,oferta,expected_offerings=args.expected_offerings,expected_courses=json.loads(args.expected_courses),teacher_names='authorized' if args.docentes_autorizados or args.catalog_mode == 'authorized' else 'pseudonyms',catalog_source=args.catalog_mode)
        finally: engine.dispose()
    except (InvalidCatalog, OSError, json.JSONDecodeError) as exc:
        raise SystemExit('Importación rechazada: '+(str(exc) if isinstance(exc,InvalidCatalog) else 'archivo inválido')) from None
    print(f'Importación publicada: snapshot {snapshot}, ofertas {len(oferta["ofertas"])}')

if __name__=='__main__': main()
