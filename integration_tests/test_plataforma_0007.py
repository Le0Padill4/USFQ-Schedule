"""Migración 0007 con el rol de mínimo privilegio `usfq_api`.

Comprueba que la API puede usar las tablas nuevas, que no puede volverse administradora ni alterar la
auditoría, y que la publicación de un snapshot anterior pasa solo por la función auditada, que exige
un administrador y protege a los estudiantes cuya carrera no exista en el catálogo de destino.
Datos y credenciales desechables.
"""
import json
import os
import secrets
import shutil
import subprocess
import unittest
import uuid
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError

from integration_tests.test_mallas_multicarrera import catalogo_autorizado, con_carrera_nueva
from persistence.catalog_import import import_catalog, republish_curriculum

URL = os.environ.get('USFQ_TEST_DATABASE_URL')
ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(URL and shutil.which('psql'), 'USFQ_TEST_DATABASE_URL y psql requeridos')
class Plataforma0007Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        password = secrets.token_urlsafe(24)
        admin = make_url(URL)
        libpq = admin.set(drivername='postgresql').render_as_string(hide_password=False)
        subprocess.run(['psql', libpq, '-q', '-v', 'ON_ERROR_STOP=1', '-v', f'clave={password}',
                        '-f', str(ROOT / 'persistence/sql/rol_api.sql')], check=True, capture_output=True, text=True)
        cls.owner = create_engine(URL)
        cls.api = create_engine(admin.set(username='usfq_api', password=password))

    @classmethod
    def tearDownClass(cls):
        cls.api.dispose()
        cls.owner.dispose()

    def usuario(self, carrera=None, curriculum=None, admin=False):
        uid = uuid.uuid4()
        with self.owner.begin() as c:
            c.execute(text("INSERT INTO app_user(id,username,password_hash) VALUES (:id,:u,'x')"),
                      {'id': uid, 'u': 'p7' + uid.hex[:12]})
            c.execute(text('INSERT INTO user_profile(user_id,nickname,career_code,curriculum_id) '
                           'VALUES (:id,:n,:c,:cv)'),
                      {'id': uid, 'n': 'Prueba', 'c': carrera, 'cv': curriculum})
            if admin:
                c.execute(text("INSERT INTO app_role(user_id,role) VALUES (:id,'admin')"), {'id': uid})
        self.addCleanup(self.borrar, uid)
        return uid

    def borrar(self, uid):
        with self.owner.begin() as c:
            c.execute(text('DELETE FROM app_user WHERE id=:id'), {'id': uid})

    def dos_snapshots(self):
        term = 'P7-T' + uuid.uuid4().hex[:10]
        malla, oferta = catalogo_autorizado(term)
        opciones = dict(expected_offerings=2, teacher_names='authorized', catalog_source='authorized')
        primero = import_catalog(self.owner, malla, oferta, expected_courses={'1CMP': 2, '1MAC': 2}, **opciones)
        segundo, _, _ = republish_curriculum(self.owner, con_carrera_nueva(malla), term=term,
                                             expected_courses={'1CMP': 2, '1MAC': 2, '9SYN': 3})
        with self.owner.connect() as c:
            cv = {r.id: r.curriculum_id for r in c.execute(
                text('SELECT id,curriculum_id FROM catalog_snapshot WHERE id IN (:a,:b)'),
                {'a': primero, 'b': segundo})}
        return term, primero, segundo, cv

    def estado(self, *ids):
        with self.owner.connect() as c:
            return {r.id: r.status for r in c.execute(
                text('SELECT id,status FROM catalog_snapshot WHERE id = ANY(:ids)'), {'ids': list(ids)})}

    def publicar(self, snapshot, actor):
        with self.api.begin() as c:
            return c.execute(text('SELECT usfq_publicar_snapshot(:s,:a)'), {'s': snapshot, 'a': actor}).scalar_one()

    def test_tablas_nuevas_con_minimo_privilegio(self):
        uid = self.usuario()
        with self.api.begin() as c:
            c.execute(text("INSERT INTO career_plan(id,user_id,name,career_code,data) "
                           "VALUES (:id,:u,'Plan',  '1CMP', CAST(:d AS jsonb))"),
                      {'id': uuid.uuid4(), 'u': uid, 'd': json.dumps({'semestres': []})})
            c.execute(text("INSERT INTO feedback_report(user_id,kind,message) "
                           "VALUES (:u,'materia','Mensaje de prueba')"), {'u': uid})
            c.execute(text('INSERT INTO user_recovery(user_id) VALUES (:u)'), {'u': uid})
            c.execute(text("INSERT INTO user_recovery_code(user_id,position,code_hash) VALUES (:u,1,'h')"), {'u': uid})
            c.execute(text("INSERT INTO admin_audit(actor_id,actor_name,action) VALUES (:u,'p','prueba')"), {'u': uid})
            roles = c.execute(text('SELECT count(*) FROM app_role WHERE user_id=:u'), {'u': uid}).scalar_one()
            self.assertEqual(roles, 0)
        with self.owner.connect() as c:
            rls = c.execute(text("SELECT count(*) FROM pg_class WHERE relname = ANY(:t) AND relrowsecurity"),
                            {'t': ['user_recovery', 'user_recovery_code', 'career_plan', 'feedback_report',
                                   'app_role', 'admin_audit']}).scalar_one()
        self.assertEqual(rls, 6)

    def test_solo_un_administrador_publica_y_queda_auditado(self):
        term, primero, segundo, _ = self.dos_snapshots()
        estudiante = self.usuario()
        with self.assertRaises(DBAPIError) as caught:
            self.publicar(primero, estudiante)
        self.assertEqual(caught.exception.orig.sqlstate, '42501')
        self.assertEqual(self.estado(primero, segundo), {primero: 'retired', segundo: 'published'})

        admin = self.usuario(admin=True)
        self.assertEqual(self.publicar(primero, admin), segundo)
        self.assertEqual(self.estado(primero, segundo), {primero: 'published', segundo: 'retired'})
        self.assertEqual(self.publicar(primero, admin), primero)  # idempotente
        with self.owner.connect() as c:
            auditoria = c.execute(text("SELECT actor_id, action, detail FROM admin_audit WHERE target=:t "
                                       "AND action='publicar_snapshot' ORDER BY id"), {'t': str(primero)}).all()
        self.assertEqual(len(auditoria), 1)
        self.assertEqual(auditoria[0].actor_id, admin)
        self.assertEqual(auditoria[0].detail, {'anterior': segundo, 'periodo': term, 'misma_oferta': True})
        self.publicar(segundo, admin)  # deja el período como estaba

    def test_no_publica_si_un_estudiante_perderia_su_carrera(self):
        _, primero, segundo, cv = self.dos_snapshots()
        self.usuario(carrera='9SYN', curriculum=cv[segundo])  # 9SYN solo existe en el segundo catálogo
        admin = self.usuario(admin=True)
        with self.assertRaises(DBAPIError) as caught:
            self.publicar(primero, admin)
        self.assertEqual(caught.exception.orig.sqlstate, '23503')
        self.assertEqual(self.estado(primero, segundo), {primero: 'retired', segundo: 'published'})

    def test_fallos_de_importacion_solo_para_administradores(self):
        estudiante, admin = self.usuario(), self.usuario(admin=True)
        with self.assertRaises(DBAPIError):
            with self.api.begin() as c:
                c.execute(text('SELECT * FROM usfq_admin_fallos_importacion(:a)'), {'a': estudiante}).all()
        with self.api.begin() as c:
            c.execute(text('SELECT * FROM usfq_admin_fallos_importacion(:a)'), {'a': admin}).all()


if __name__ == '__main__':
    unittest.main()
