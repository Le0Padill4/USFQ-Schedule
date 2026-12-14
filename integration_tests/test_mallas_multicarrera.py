"""Bloque 2: mallas multicarrera sobre PostgreSQL (datos sintéticos desechables).

Cubre la republicación de mallas reutilizando la oferta publicada, la continuidad
de los horarios guardados (snapshot con oferta equivalente), la conservación del
historial al cambiar de carrera y la importación en lotes de muchas carreras.
"""
import importlib.util
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import unittest
import uuid
from copy import deepcopy
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from api.app import create_app
from persistence.catalog_import import InvalidCatalog, _import_catalog, import_catalog, republish_curriculum
from persistence.repository import CatalogRepository, limpiar_cache

URL = os.environ.get('USFQ_TEST_DATABASE_URL')
ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).parent / 'fixtures'
ORIGIN = 'https://schedule.test'
SECRET = b'synthetic-test-secret-at-least-32bytes'
FUENTE = 'https://wsexternal.usfq.edu.ec/MallaCurricular-USFQ/DetalleMallaCurricular/DetalleMalla'


def catalogo_autorizado(term):
    """Malla y oferta sintéticas con la forma de un catálogo autorizado (sin datos reales)."""
    malla = json.loads((FIXTURES / 'mallas.json').read_text(encoding='utf-8'))
    oferta = json.loads((FIXTURES / 'oferta.json').read_text(encoding='utf-8'))
    malla.update(source=FUENTE, retrieved='2026-12-01T00:00:00Z')
    otra = deepcopy(malla['careers']['1CMP'])
    otra['career'] = '1MAC'
    malla['careers']['1MAC'] = otra
    oferta['periodo'] = term
    oferta['fuente'] = 'https://catalogodecursos.usfq.edu.ec'
    for row in oferta['ofertas']:
        row.update(docente='Persona de Prueba', docentes=['Persona de Prueba'])
    return malla, oferta


def con_carrera_nueva(malla):
    """Agrega 9SYN (extraída automáticamente) que comparte SYN 1001 y tiene una materia propia."""
    nueva = deepcopy(malla)
    nueva['retrieved'] = '2026-12-13T00:00:00Z'
    nueva['careers']['9SYN'] = {
        'career': '9SYN', 'title': 'Carrera Sintética Nueve', 'modality': 'Presencial',
        'colegio': 'Colegio Sintético', 'verificacion': 'extraida_automaticamente',
        'fuente': FUENTE + '?codigoCarrera=9SYN', 'consultado': '2026-12-13T00:00:00Z',
        'creditos_totales_publicados': 3, 'nombre_banner': 'CARRERA SINTETICA',
        'courses': [
            {'code': 'SYN 1001', 'name': 'Introducción Sintética', 'credits': 0, 'sem': 1, 'req': '',
             'estado_requisito': 'sin_requisitos'},
            {'code': 'SYN 3001', 'name': 'Propia Sintética', 'credits': 3, 'sem': 2, 'req': 'SYN 1001',
             'estado_requisito': 'publicado', 'notas_minimas': {'SYN 1001': 'C'}},
            {'code': 'SYN 3002', 'name': 'Regla Desconocida', 'credits': 0, 'sem': 3, 'req': '',
             'estado_requisito': 'no_interpretable'},
        ],
    }
    return nueva


class CatalogoPublicadoTest(unittest.TestCase):
    """El catálogo del repositorio pasa las mismas validaciones que la importación (sin base de datos)."""

    def test_mallas_y_oferta_del_repositorio_son_importables(self):
        from persistence.catalog_import import validate
        mallas = json.loads((ROOT / 'public/data/mallas.json').read_text(encoding='utf-8'))
        oferta = json.loads((ROOT / 'public/data/oferta.json').read_text(encoding='utf-8'))
        validate(mallas, oferta)  # lanza InvalidCatalog con el código del defecto

    def test_filas_originales_de_requisitos(self):
        from persistence.catalog_import import validate_course_info
        fila = {'abre': '(', 'conector': '', 'materia': 'SYN', 'curso': '1001', 'descripcion': 'Sintética',
                'nota': 'C', 'cierra': ''}
        base = {'code': 'SYN 9', 'estado_requisito': 'no_interpretable', 'req': ''}
        validate_course_info(dict(base, req_original=[fila]))
        for malas in ([dict(fila, extra='x')], [dict(fila, descripcion='<b>')], [['SYN', '1001']], 'texto'):
            with self.assertRaises(InvalidCatalog, msg=malas):
                validate_course_info(dict(base, req_original=malas))


@unittest.skipUnless(URL, 'USFQ_TEST_DATABASE_URL required')
class MallasMulticarreraTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(URL)
        self.addCleanup(self.engine.dispose)
        self.addCleanup(limpiar_cache)
        self.term = 'TEST-' + uuid.uuid4().hex

    def cliente(self, **kw):
        app = create_app(self.engine, ORIGIN, SECRET, catalog_source='authorized', academic_term=self.term)
        client = TestClient(app, base_url=ORIGIN, headers={'origin': ORIGIN}, **kw)
        self.addCleanup(client.close)
        return client

    def borrar_usuario(self, name):
        with self.engine.begin() as c:
            c.execute(text('DELETE FROM app_user WHERE username=:n'), {'n': name})

    def registrar(self, client, carrera):
        name = 'mc' + uuid.uuid4().hex[:12]
        cuenta = {'usuario': name, 'password': 'synthetic-password', 'nickname': 'Prueba'}
        self.assertEqual(client.post('/api/v1/auth/register', json=cuenta).status_code, 201)
        # La base de pruebas es compartida: sin limpiar, esta carrera quedaría «en uso» para otras pruebas.
        self.addCleanup(self.borrar_usuario, name)
        headers = {'X-CSRF-Token': client.get('/api/v1/auth/session').json()['csrf']}
        r = client.patch('/api/v1/me/profile', headers=headers, json={'carrera': carrera})
        self.assertEqual(r.status_code, 200, r.text)
        return name, headers

    def test_republicar_mallas_conserva_oferta_y_horarios_guardados(self):
        malla, oferta = catalogo_autorizado(self.term)
        opciones = dict(expected_offerings=2, teacher_names='authorized', catalog_source='authorized')
        primero = import_catalog(self.engine, malla, oferta, expected_courses={'1CMP': 2, '1MAC': 2}, **opciones)
        client = self.cliente()
        name, _ = self.registrar(client, '1CMP')
        horario = uuid.uuid4()
        with self.engine.begin() as c:
            user = c.execute(text('SELECT id FROM app_user WHERE username=:n'), {'n': name}).scalar_one()
            c.execute(text("INSERT INTO saved_schedule(id,user_id,snapshot_id,name,origin) "
                           "VALUES (:id,:u,:s,'Antes de republicar','manual')"),
                      {'id': horario, 'u': user, 's': primero})
            c.execute(text("INSERT INTO saved_schedule_offering(schedule_id,snapshot_id,nrc) VALUES (:id,:s,'001')"),
                      {'id': horario, 's': primero})

        nueva = con_carrera_nueva(malla)
        conteos = {'1CMP': 2, '1MAC': 2, '9SYN': 3}
        segundo, base, n = republish_curriculum(self.engine, nueva, term=self.term, expected_courses=conteos)
        self.assertEqual((base, n), (primero, 2))
        self.assertNotEqual(segundo, primero)
        self.assertEqual(CatalogRepository(self.engine).published_snapshot(self.term)['id'], segundo)
        with self.engine.connect() as c:
            estados = dict(c.execute(text('SELECT id,status FROM catalog_snapshot WHERE term_id=:t'),
                                     {'t': self.term}).all())
            ofertas = c.execute(text('SELECT count(*) FROM offering WHERE snapshot_id=:s'), {'s': segundo}).scalar_one()
            huellas = c.execute(text('SELECT count(DISTINCT offer_digest) FROM catalog_snapshot WHERE term_id=:t'),
                                {'t': self.term}).scalar_one()
        self.assertEqual(estados, {primero: 'retired', segundo: 'published'})
        self.assertEqual((ofertas, huellas), (2, 1))
        # Idempotente: la misma malla no crea otro snapshot.
        self.assertEqual(republish_curriculum(self.engine, nueva, term=self.term, expected_courses=conteos)[0], segundo)
        # Si la oferta publicada cambió entre la lectura y la publicación, no se publica nada.
        with self.assertRaises(InvalidCatalog) as e:
            _import_catalog(self.engine, nueva, oferta, expected_courses=conteos, base_snapshot=primero, **opciones)
        self.assertEqual(str(e.exception), 'CATALOGO_CAMBIO')

        guardados = client.get('/api/v1/me/schedules').json()
        self.assertEqual([(h['id'], h['historico']) for h in guardados], [(str(horario), False)])
        detalle = client.get(f'/api/v1/me/schedules/{horario}').json()
        self.assertFalse(detalle['historico'])
        self.assertIsNotNone(detalle['detalle'])

        carreras = {c['id']: c for c in client.get('/api/v1/careers').json()['carreras']}
        self.assertEqual(set(carreras), {'1CMP', '1MAC', '9SYN'})
        self.assertEqual(carreras['9SYN']['colegio'], 'Colegio Sintético')
        self.assertEqual(carreras['9SYN']['reglas_desconocidas'], 1)
        curriculum = client.get('/api/v1/careers/9SYN/curriculum').json()
        self.assertEqual(curriculum['verificacion'], 'extraida_automaticamente')
        estados_req = {m['codigo']: m['estado_requisito'] for m in curriculum['materias']}
        self.assertEqual(estados_req['SYN 3002'], 'no_interpretable')

    def test_cambio_de_carrera_conserva_historial_sin_inventar_equivalencias(self):
        malla, oferta = catalogo_autorizado(self.term)
        nueva = con_carrera_nueva(malla)
        import_catalog(self.engine, nueva, oferta, expected_offerings=2,
                       expected_courses={'1CMP': 2, '1MAC': 2, '9SYN': 3},
                       teacher_names='authorized', catalog_source='authorized')
        client = self.cliente()
        _, headers = self.registrar(client, '1CMP')
        r = client.put('/api/v1/me/passed-courses', headers=headers,
                       json={'aprobadas': ['SYN 1001', 'SYN 1002'], 'equivalencias': {}})
        self.assertEqual(r.status_code, 200, r.text)
        r = client.patch('/api/v1/me/profile', headers=headers, json={'carrera': '9SYN'})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()['ignoradas'], ['SYN 1002'])
        progreso = client.get('/api/v1/me/passed-courses').json()
        self.assertEqual(progreso['aprobadas'], ['SYN 1001'])  # compartida: aplica sin equivalencias
        self.assertEqual(progreso['historial']['aprobadas'], ['SYN 1002'])
        elegibilidad = {m['codigo']: m for m in client.get('/api/v1/me/eligibility').json()['materias']}
        self.assertEqual(elegibilidad['SYN 3001']['estado'], 'habilitada')
        self.assertEqual(elegibilidad['SYN 3001']['notas_minimas'], {'SYN 1001': 'C'})
        self.assertEqual(elegibilidad['SYN 3002']['estado'], 'desconocida')
        # Guardar la malla nueva no borra el historial de la anterior; volver la recupera.
        r = client.put('/api/v1/me/passed-courses', headers=headers, json={'aprobadas': ['SYN 1001', 'SYN 3001'],
                                                                           'equivalencias': {}})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(client.patch('/api/v1/me/profile', headers=headers, json={'carrera': '1CMP'}).status_code, 200)
        progreso = client.get('/api/v1/me/passed-courses').json()
        self.assertEqual(progreso['aprobadas'], ['SYN 1001', 'SYN 1002'])
        self.assertEqual(progreso['historial']['aprobadas'], ['SYN 3001'])
        # Un catálogo que quite una carrera elegida por algún usuario no se publica.
        self.assertEqual(client.patch('/api/v1/me/profile', headers=headers, json={'carrera': '9SYN'}).status_code, 200)
        with self.assertRaises(InvalidCatalog) as e:
            import_catalog(self.engine, malla, oferta, expected_offerings=2, expected_courses={'1CMP': 2, '1MAC': 2},
                           teacher_names='authorized', catalog_source='authorized')
        self.assertEqual(str(e.exception), 'CARRERA_EN_USO')

    def test_importacion_en_lotes_de_muchas_carreras(self):
        malla, oferta = catalogo_autorizado(self.term)
        grande = deepcopy(malla)
        grande['retrieved'] = '2026-12-13T' + uuid.uuid4().hex[:6]
        for i in range(40):
            codigo = f'9S{i:02d}'
            cursos = [{'code': f'SYN {5000 + j}', 'name': f'Sintética {j}', 'credits': 3, 'sem': 1 + j // 6,
                       'req': '' if j == 0 else f'SYN {5000 + j - 1} | SYN 1001', 'estado_requisito': 'publicado' if j
                       else 'sin_requisitos'} for j in range(45)]
            grande['careers'][codigo] = {'career': codigo, 'title': f'Carrera {i}', 'modality': '', 'courses': cursos,
                                         'verificacion': 'extraida_automaticamente', 'fuente': FUENTE,
                                         'consultado': '2026-12-13T00:00:00Z'}
        conteos = {c: len(v['courses']) for c, v in grande['careers'].items()}
        sid = import_catalog(self.engine, grande, oferta, expected_offerings=2, expected_courses=conteos,
                             teacher_names='authorized', catalog_source='authorized')
        # Consultas SQL por carga del catálogo: constantes, no crecen con el número de carreras.
        from sqlalchemy import event
        sentencias = []
        contar = lambda *a, **k: sentencias.append(a[2])  # noqa: E731 (cursor_execute: statement es el 3.º)
        event.listen(self.engine, 'before_cursor_execute', contar)
        try:
            limpiar_cache()
            repo = CatalogRepository(self.engine)
            catalogo = repo.service_catalog_snapshot(sid)
            fallo = len(sentencias)
            self.assertIs(repo.service_catalog_snapshot(sid), catalogo)
            acierto = len(sentencias) - fallo
        finally:
            event.remove(self.engine, 'before_cursor_execute', contar)
        self.assertEqual((fallo, acierto), (2, 1), sentencias)
        self.assertEqual(len(catalogo.mallas), 42)
        self.assertEqual(catalogo.mallas._hechas, {})  # ninguna malla construida hasta usarla
        with self.engine.connect() as c:
            mid = c.execute(text('SELECT curriculum_id FROM catalog_snapshot WHERE id=:s'), {'s': sid}).scalar_one()
            cursos = c.execute(text('SELECT count(*) FROM curriculum_course WHERE snapshot_id=:m'),
                               {'m': mid}).scalar_one()
            alternativas = c.execute(text('SELECT count(*) FROM requirement_alternative WHERE snapshot_id=:m'),
                                     {'m': mid}).scalar_one()
        self.assertEqual(cursos, sum(conteos.values()))
        self.assertEqual(alternativas, 6 + 40 * 44 * 2)  # fixture: 3 en 1CMP y 3 en 1MAC; luego 2 por materia


# Conteos de datos de usuarios (sin contenido personal): la republicación no debe cambiarlos.
TABLAS_DE_USUARIOS = ('app_user', 'user_session', 'user_profile', 'user_passed_course', 'user_equivalence',
                      'user_preference', 'saved_schedule', 'saved_schedule_offering')


def _endurecer_rls(engine):
    ruta = ROOT / 'persistence/migrations/versions/0005_rls_supabase.py'
    spec = importlib.util.spec_from_file_location('m0005', ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    with engine.begin() as c:
        c.execute(text(modulo.ENDURECER))  # idempotente


def _psql(admin_url, script, **variables):
    libpq = make_url(admin_url).set(drivername='postgresql').render_as_string(hide_password=False)
    args = ['psql', libpq, '-q', '-v', 'ON_ERROR_STOP=1']
    for k, v in variables.items():
        args += ['-v', f'{k}={v}']
    subprocess.run(args + ['-f', str(ROOT / script)], check=True, capture_output=True, text=True)


@unittest.skipUnless(URL and shutil.which('psql'), 'USFQ_TEST_DATABASE_URL y psql requeridos')
class RepublicacionComoImportadorTest(unittest.TestCase):
    """Ensayo del procedimiento de producción: el mismo comando, con usfq_importador y RLS activo."""

    cliente = MallasMulticarreraTest.cliente
    registrar = MallasMulticarreraTest.registrar
    borrar_usuario = MallasMulticarreraTest.borrar_usuario

    def setUp(self):
        self.engine = create_engine(URL)
        self.addCleanup(self.engine.dispose)
        self.addCleanup(limpiar_cache)
        self.term = 'TEST-' + uuid.uuid4().hex
        _endurecer_rls(self.engine)
        self.clave = secrets.token_urlsafe(24)
        _psql(URL, 'persistence/sql/rol_importador.sql', clave=self.clave)
        self.url_importador = make_url(URL).set(username='usfq_importador', password=self.clave).render_as_string(
            hide_password=False)

    def conteos_usuarios(self):
        with self.engine.connect() as c:
            return {t: c.execute(text(f'SELECT count(*) FROM {t}')).scalar_one() for t in TABLAS_DE_USUARIOS}

    def oferta_publicada(self):
        with self.engine.connect() as c:
            sid, digest = c.execute(text("SELECT id, offer_digest FROM catalog_snapshot WHERE term_id=:t "
                                         "AND status='published'"), {'t': self.term}).one()
            filas = c.execute(text('SELECT nrc, course_code, raw::text, capacity, enrolled, component, link_raw '
                                   'FROM offering WHERE snapshot_id=:s ORDER BY nrc'), {'s': sid}).all()
            docentes = c.execute(text('SELECT nrc, position, label FROM offering_instructor WHERE snapshot_id=:s '
                                      'ORDER BY nrc, position'), {'s': sid}).all()
            reuniones = c.execute(text('SELECT nrc, day, start_minute, end_minute FROM meeting WHERE snapshot_id=:s '
                                       'ORDER BY 1, 2, 3, 4'), {'s': sid}).all()
            restricciones = c.execute(text('SELECT nrc, kind, position, value FROM offering_restriction '
                                           'WHERE snapshot_id=:s ORDER BY 1, 2, 3'), {'s': sid}).all()
            vinculos = c.execute(text('SELECT nrc, position, code FROM offering_link WHERE snapshot_id=:s '
                                      'ORDER BY 1, 2'), {'s': sid}).all()
        return sid, digest, (filas, docentes, reuniones, restricciones, vinculos)

    def verificacion_sql(self):
        """scripts/produccion/verificar_catalogo.sql (solo lectura): {sección: filas}."""
        libpq = make_url(URL).set(drivername='postgresql').render_as_string(hide_password=False)
        r = subprocess.run(['psql', libpq, '-X', '-A', '-t', '-q', '-v', 'ON_ERROR_STOP=1',
                            '-v', f'periodo={self.term}',
                            '-f', str(ROOT / 'scripts/produccion/verificar_catalogo.sql')],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        secciones, actual = {}, None
        for linea in r.stdout.splitlines():
            if linea.startswith('== '):
                actual = linea.split('.')[0][3:]
                secciones[actual] = []
            elif linea and actual:
                secciones[actual].append(linea)
        return secciones

    def republicar(self, mallas, conteos, ofertas=2):
        with tempfile.TemporaryDirectory() as tmp:
            ruta_m, ruta_c = Path(tmp) / 'mallas.json', Path(tmp) / 'conteos.json'
            ruta_m.write_text(json.dumps(mallas, ensure_ascii=False), encoding='utf-8')
            ruta_c.write_text(json.dumps(conteos), encoding='utf-8')
            env = dict(os.environ, USFQ_DATABASE_URL=self.url_importador)
            return subprocess.run(
                [sys.executable, '-m', 'persistence.import_cli', '--catalog-mode', 'authorized',
                 '--mallas', str(ruta_m),
                 '--reutilizar-oferta-publicada', self.term, '--expected-offerings', str(ofertas),
                 '--expected-courses', '@' + str(ruta_c)],
                cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)

    def test_republicacion_con_el_rol_importador_conserva_oferta_y_usuarios(self):
        malla, oferta = catalogo_autorizado(self.term)
        anterior = import_catalog(self.engine, malla, oferta, expected_offerings=2,
                                  expected_courses={'1CMP': 2, '1MAC': 2}, teacher_names='authorized',
                                  catalog_source='authorized')
        client = self.cliente()
        name, _ = self.registrar(client, '1CMP')
        horario = uuid.uuid4()
        with self.engine.begin() as c:
            user = c.execute(text('SELECT id FROM app_user WHERE username=:n'), {'n': name}).scalar_one()
            c.execute(text("INSERT INTO saved_schedule(id,user_id,snapshot_id,name,origin) "
                           "VALUES (:id,:u,:s,'Antes de republicar','manual')"),
                      {'id': horario, 'u': user, 's': anterior})
            c.execute(text("INSERT INTO saved_schedule_offering(schedule_id,snapshot_id,nrc) VALUES (:id,:s,'001')"),
                      {'id': horario, 's': anterior})
        usuarios_antes = self.conteos_usuarios()
        sid_antes, digest_antes, oferta_antes = self.oferta_publicada()
        sql_antes = self.verificacion_sql()

        nueva = con_carrera_nueva(malla)
        conteos = {'1CMP': 2, '1MAC': 2, '9SYN': 3}
        r = self.republicar(nueva, conteos)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertIn(f'Oferta reutilizada del snapshot {anterior}', r.stdout)
        self.assertNotIn('Persona de Prueba', r.stdout + r.stderr)  # sin nombres de docentes en la salida

        sid, digest, oferta_despues = self.oferta_publicada()
        self.assertNotEqual(sid, sid_antes)
        self.assertEqual(digest, digest_antes)  # misma huella: los horarios guardados no pasan a históricos
        self.assertEqual(oferta_despues, oferta_antes)  # NRC, docentes, horarios, cupos, restricciones y vínculos
        self.assertEqual(self.conteos_usuarios(), usuarios_antes)
        sql_despues = self.verificacion_sql()  # el mismo SQL que se usa en producción
        self.assertEqual(sql_despues['5'], sql_antes['5'])  # usuarios: conteos y huellas idénticos
        self.assertEqual([f.split('|')[1:] for f in sql_despues['3']], [f.split('|')[1:] for f in sql_antes['3']])
        self.assertEqual(sql_antes['4'][0].split('|')[0], '2')
        self.assertEqual(sql_despues['4'][0].split('|')[0], '3')
        with self.engine.connect() as c:
            estados = dict(c.execute(text('SELECT id, status FROM catalog_snapshot WHERE term_id=:t'),
                                     {'t': self.term}).all())
        self.assertEqual(estados, {sid_antes: 'retired', sid: 'published'})  # el anterior se conserva (rollback)

        guardados = client.get('/api/v1/me/schedules').json()
        self.assertEqual([(h['id'], h['historico']) for h in guardados], [(str(horario), False)])
        carreras = {c['id'] for c in client.get('/api/v1/careers').json()['carreras']}
        self.assertEqual(carreras, {'1CMP', '1MAC', '9SYN'})

        # Idempotente: repetir el mismo comando no crea otro snapshot ni cambia nada.
        r = self.republicar(nueva, conteos)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self.oferta_publicada()[0], sid)
        self.assertEqual(self.conteos_usuarios(), usuarios_antes)

        # Un conteo de NRC distinto del publicado (p. ej. 1181 contra otra base) se rechaza sin publicar nada.
        r = self.republicar(nueva, conteos, ofertas=1181)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('CONTEO_OFERTAS', r.stderr + r.stdout)
        self.assertEqual(self.oferta_publicada()[0], sid)


if __name__ == '__main__':
    unittest.main()
