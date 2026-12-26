"""Importa catálogos JSON locales (sintéticos por defecto) sin imprimir su contenido.

Dos modos:

* Importación completa: ``--mallas`` y ``--oferta``.
* Republicación de mallas: ``--mallas`` y ``--reutilizar-oferta-publicada PERIODO``.
  Copia la oferta del snapshot publicado de ese período (no se vuelve a extraer
  ni se necesita el archivo privado) y publica un snapshot con las mallas nuevas.

``--expected-courses`` acepta JSON en línea o ``@ruta.json`` (p. ej. el
``conteos.json`` que genera ``scripts/mallas/construir_catalogo.py``).
"""
import argparse
import json
import os
from sqlalchemy import create_engine
from persistence.catalog_import import import_catalog, republish_curriculum, InvalidCatalog


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidCatalog('CLAVE_DUPLICADA')
        result[key] = value
    return result


def expected_courses(value):
    if value.startswith('@'):
        with open(value[1:],encoding='utf8') as f: return json.load(f, object_pairs_hook=unique_keys)
    return json.loads(value, object_pairs_hook=unique_keys)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--mallas',required=True)
    origin=p.add_mutually_exclusive_group(required=True)
    origin.add_argument('--oferta')
    origin.add_argument('--reutilizar-oferta-publicada',metavar='PERIODO',help='publica mallas nuevas con la oferta ya publicada de PERIODO')
    p.add_argument('--expected-offerings',type=int,help='obligatorio con --oferta; con --reutilizar-oferta-publicada, por defecto la cantidad publicada')
    p.add_argument('--expected-courses',required=True,help='JSON o @archivo: carrera a cantidad esperada')
    p.add_argument('--docentes-autorizados',action='store_true',help='catálogo funcional autorizado: acepta los nombres de docentes publicados (nunca correos ni identificadores)')
    p.add_argument('--catalog-mode',choices=('authorized','synthetic'),default='synthetic')
    args=p.parse_args()
    if args.oferta and args.expected_offerings is None: p.error('--expected-offerings es obligatorio con --oferta')
    url=os.environ.get('USFQ_DATABASE_URL','')
    if not url.startswith('postgresql+psycopg://'): p.error('USFQ_DATABASE_URL debe indicar PostgreSQL explícitamente')
    try:
        with open(args.mallas,encoding='utf8') as f: mallas=json.load(f, object_pairs_hook=unique_keys)
        expected=expected_courses(args.expected_courses)
        engine=create_engine(url, hide_parameters=True)
        try:
            if args.oferta:
                with open(args.oferta,encoding='utf8') as f: oferta=json.load(f, object_pairs_hook=unique_keys)
                snapshot=import_catalog(engine,mallas,oferta,expected_offerings=args.expected_offerings,expected_courses=expected,teacher_names='authorized' if args.docentes_autorizados or args.catalog_mode == 'authorized' else 'pseudonyms',catalog_source=args.catalog_mode)
                count=len(oferta['ofertas'])
            else:
                snapshot,base,count=republish_curriculum(engine,mallas,term=args.reutilizar_oferta_publicada,expected_courses=expected,catalog_source=args.catalog_mode,expected_offerings=args.expected_offerings)
                print(f'Oferta reutilizada del snapshot {base}')
        finally: engine.dispose()
    except (InvalidCatalog, OSError, json.JSONDecodeError) as exc:
        raise SystemExit('Importación rechazada: '+(str(exc) if isinstance(exc,InvalidCatalog) else 'archivo inválido')) from None
    print(f'Importación publicada: snapshot {snapshot}, ofertas {count}, carreras {len(mallas["careers"])}')

if __name__=='__main__': main()
