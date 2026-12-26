"""El contexto complementario de un horario es privado y se elimina con él."""
import os
import unittest

from sqlalchemy import create_engine, text


@unittest.skipUnless(os.environ.get('USFQ_TEST_DATABASE_URL'), 'Requiere PostgreSQL de prueba')
class PrivacidadDoble(unittest.TestCase):
    def test_rls_permisos_ciclo_de_vida(self):
        engine = create_engine(os.environ['USFQ_TEST_DATABASE_URL'])
        self.addCleanup(engine.dispose)
        with engine.connect() as c:
            self.assertTrue(c.scalar(text("""
              SELECT relrowsecurity FROM pg_class WHERE oid=to_regclass('schedule_dual')""")))
            self.assertEqual(c.scalar(text("""
              SELECT confdeltype FROM pg_constraint
              WHERE conrelid='schedule_dual'::regclass AND confrelid='saved_schedule'::regclass
                AND contype='f'""")), 'c')
            self.assertFalse(c.scalar(text("""
              SELECT EXISTS(SELECT 1 FROM information_schema.table_privileges
                WHERE table_schema=current_schema() AND table_name='schedule_dual'
                AND grantee IN ('anon','authenticated','PUBLIC'))""")))
