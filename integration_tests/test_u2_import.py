"""Integration contract for PostgreSQL import; only use a disposable database."""
import copy
import json
import os
from pathlib import Path
import threading
import unittest
import uuid
from sqlalchemy import event
from sqlalchemy import create_engine, text

from persistence.catalog_import import import_catalog, InvalidCatalog
from persistence.repository import CatalogRepository

URL = os.environ.get("USFQ_TEST_DATABASE_URL")
ROOT = Path(__file__).parent / "fixtures"

@unittest.skipUnless(URL, "USFQ_TEST_DATABASE_URL required")
class ImportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(URL)

    @classmethod
    def tearDownClass(cls):
        cls.engine.dispose()

    def setUp(self):
        self.mallas = json.loads((ROOT / "mallas.json").read_text())
        self.oferta = json.loads((ROOT / "oferta.json").read_text())
        self.term = "SYN-" + uuid.uuid4().hex
        self.oferta["periodo"] = self.term

    def test_idempotence_rollback_and_repository(self):
        first = import_catalog(self.engine, self.mallas, self.oferta, expected_offerings=2, expected_courses={'1CMP':2})
        second = import_catalog(self.engine, self.mallas, self.oferta, expected_offerings=2, expected_courses={'1CMP':2})
        self.assertEqual(first, second)
        repository = CatalogRepository(self.engine)
        self.assertEqual(repository.documents(self.term), (self.mallas, self.oferta))
        self.assertEqual(repository.instructors(self.term,'001'), ['Docente Sintético 001','Docente Sintético 002'])
        self.assertEqual(repository.links(self.term,'001'), ['A','B'])
        self.assertEqual(repository.prerequisite_groups(self.term,'1CMP','SYN 1002'), [['SYN 1001','SYN 1003'],['SYN 1004']])
        self.assertEqual(repository.offerings(self.term,nrc='002')[0]['restriction_state'], 'unknown')
        self.assertEqual(repository.offerings(self.term,nrc='002')[0]['meeting_state'], 'unknown')
        with self.assertRaises(InvalidCatalog): import_catalog(self.engine, self.mallas, self.oferta, expected_offerings=3, expected_courses={'1CMP':2})
        self.assertEqual(len(repository.meetings(self.term,'001')), 2)
        self.assertEqual(repository.restrictions(self.term,'001'), {'carreras_incluidos':['1CMP']})
        with self.engine.connect() as c:
            self.assertEqual(c.execute(text('SELECT count(*) FROM catalog_snapshot WHERE term_id=:term'), {'term':self.term}).scalar_one(), 1)
        broken = copy.deepcopy(self.oferta)
        broken['ofertas'].append(copy.deepcopy(broken['ofertas'][0]))
        with self.assertRaises(InvalidCatalog): import_catalog(self.engine,self.mallas,broken,expected_offerings=2,expected_courses={'1CMP':2})
        mismatch = copy.deepcopy(self.oferta)
        mismatch['ofertas'][0]['vinculos'] = ['DIFFERENT']
        with self.assertRaises(InvalidCatalog): import_catalog(self.engine,self.mallas,mismatch,expected_offerings=2,expected_courses={'1CMP':2})
        safe_identifier = copy.deepcopy(self.oferta)
        safe_identifier['periodo'] = 'SYN-A1234567890B'
        import_catalog(self.engine,self.mallas,safe_identifier,expected_offerings=2,expected_courses={'1CMP':2})
        id_metadata = copy.deepcopy(self.mallas)
        id_metadata['note'] = 'Identificador sintético 1234567890'
        with self.assertRaises(InvalidCatalog): import_catalog(self.engine,id_metadata,self.oferta,expected_offerings=2,expected_courses={'1CMP':2})
        unsafe_metadata = copy.deepcopy(self.mallas)
        unsafe_metadata['note'] = 'Contacto privado: fake@example.test'
        with self.assertRaises(InvalidCatalog): import_catalog(self.engine,unsafe_metadata,self.oferta,expected_offerings=2,expected_courses={'1CMP':2})
        self.assertEqual(repository.documents(self.term), (self.mallas,self.oferta))
        unsafe = copy.deepcopy(self.oferta)
        unsafe['ofertas'][0]['docentes'] = ['unsafe']
        with self.assertRaises(InvalidCatalog): import_catalog(self.engine,self.mallas,unsafe,expected_offerings=2,expected_courses={'1CMP':2})
        with self.engine.connect() as c:
            self.assertGreaterEqual(c.execute(text("SELECT count(*) FROM import_failure WHERE category='validation'")).scalar_one(), 2)
        self.assertEqual(repository.documents(self.term), (self.mallas, self.oferta))
        changed = copy.deepcopy(self.oferta)
        changed['ofertas'][0]['cupos'] = 21
        def fail_during_insert(conn, cursor, statement, parameters, context, executemany):
            if statement.startswith('INSERT INTO offering('):
                raise RuntimeError('injected failure')
        event.listen(self.engine, 'before_cursor_execute', fail_during_insert)
        try:
            with self.assertRaises(RuntimeError): import_catalog(self.engine, self.mallas, changed, expected_offerings=2, expected_courses={'1CMP':2})
        finally:
            event.remove(self.engine, 'before_cursor_execute', fail_during_insert)
        self.assertEqual(repository.documents(self.term), (self.mallas, self.oferta))
        with self.engine.connect() as c:
            self.assertEqual(c.execute(text('SELECT count(*) FROM catalog_snapshot WHERE term_id=:term'), {'term':self.term}).scalar_one(), 1)
            self.assertGreaterEqual(c.execute(text("SELECT count(*) FROM import_failure WHERE category='storage'")).scalar_one(), 1)

    def test_authorized_teacher_names_only_with_explicit_flag(self):
        # Nombres inventados: el modo autorizado acepta etiquetas de nombre, nunca correos ni números.
        named = copy.deepcopy(self.oferta)
        named['ofertas'][0]['docentes'] = ['Alfa Beta, Ana María', 'Docente Sintético 002']
        named['ofertas'][0]['docente'] = ' / '.join(named['ofertas'][0]['docentes'])
        with self.assertRaises(InvalidCatalog) as default:
            import_catalog(self.engine,self.mallas,named,expected_offerings=2,expected_courses={'1CMP':2})
        self.assertEqual(str(default.exception), 'DATO_PERSONAL')
        import_catalog(self.engine,self.mallas,named,expected_offerings=2,expected_courses={'1CMP':2},teacher_names='authorized')
        self.assertEqual(CatalogRepository(self.engine).instructors(self.term,'001'), ['Alfa Beta, Ana María','Docente Sintético 002'])
        for label in ('ana@ejemplo.edu', 'Ana 0912345678', '<b>Ana</b>'):
            leaked = copy.deepcopy(named)
            leaked['ofertas'][0]['docentes'] = [label]
            leaked['ofertas'][0]['docente'] = label
            with self.assertRaises(InvalidCatalog):
                import_catalog(self.engine,self.mallas,leaked,expected_offerings=2,expected_courses={'1CMP':2},teacher_names='authorized')

    def test_concurrent_imports(self):
        barrier = threading.Barrier(2)
        outcomes = []
        def worker():
            try:
                barrier.wait()
                outcomes.append(import_catalog(self.engine, self.mallas, self.oferta, expected_offerings=2, expected_courses={'1CMP':2}))
            except Exception as exc:
                outcomes.append(exc)
        threads = [threading.Thread(target=worker) for _ in range(2)]
        for t in threads: t.start()
        for t in threads: t.join(20)
        self.assertFalse(any(t.is_alive() for t in threads))
        self.assertEqual(len(outcomes), 2)
        self.assertTrue(all(isinstance(x,int) for x in outcomes), outcomes)
        self.assertEqual(outcomes[0], outcomes[1])
        with self.engine.connect() as c:
            self.assertEqual(c.execute(text("SELECT count(*) FROM catalog_snapshot WHERE status='published' AND term_id=:term"), {'term':self.term}).scalar_one(), 1)

    def test_concurrent_different_catalogs_and_period_scoping(self):
        other = copy.deepcopy(self.oferta)
        other['ofertas'][0]['cupos'] = 21
        barrier = threading.Barrier(2)
        outcomes = []
        def worker(doc):
            try:
                barrier.wait()
                outcomes.append(import_catalog(self.engine,self.mallas,doc,expected_offerings=2,expected_courses={'1CMP':2}))
            except Exception as exc:
                outcomes.append(exc)
        threads = [threading.Thread(target=worker,args=(doc,)) for doc in (self.oferta,other)]
        for t in threads: t.start()
        for t in threads: t.join(20)
        self.assertFalse(any(t.is_alive() for t in threads))
        self.assertEqual(len(outcomes),2)
        self.assertTrue(all(isinstance(x,int) for x in outcomes),outcomes)
        self.assertNotEqual(outcomes[0],outcomes[1])
        with self.engine.connect() as c:
            rows = c.execute(text("SELECT status,count(*) FROM catalog_snapshot WHERE term_id=:term GROUP BY status"),{'term':self.term}).all()
            self.assertEqual(dict(rows), {'published':1, 'retired':1})
        another = copy.deepcopy(self.oferta)
        another['periodo'] = self.term + '-B'
        import_catalog(self.engine,self.mallas,another,expected_offerings=2,expected_courses={'1CMP':2})
        repo = CatalogRepository(self.engine)
        self.assertEqual(repo.offerings(self.term,nrc='001')[0]['nrc'],'001')
        self.assertEqual(repo.offerings(another['periodo'],nrc='001')[0]['nrc'],'001')
