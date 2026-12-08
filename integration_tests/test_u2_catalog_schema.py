"""PostgreSQL integration tests; requires a disposable database URL."""
import os
import unittest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

URL = os.environ.get("USFQ_TEST_DATABASE_URL")

@unittest.skipUnless(URL, "USFQ_TEST_DATABASE_URL required (disposable database)")
class CatalogSchemaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(URL)

    @classmethod
    def tearDownClass(cls):
        cls.engine.dispose()

    def test_constraints_and_period_identity(self):
        with self.engine.connect() as c:
            tx = c.begin()
            try:
                c.execute(text("INSERT INTO academic_term(id) VALUES ('SYN-A'),('SYN-B')"))
                ids = c.execute(text("INSERT INTO catalog_snapshot(term_id, source, digest) VALUES ('SYN-A','synthetic',:a),('SYN-B','synthetic',:b) RETURNING id"), {"a":"a"*64,"b":"b"*64}).scalars().all()
                for sid, term in zip(ids, ('SYN-A','SYN-B')):
                    c.execute(text("INSERT INTO offering(snapshot_id, term_id, nrc, course_code, raw) VALUES (:id,:term,'001','SYN 101','{}')"), {"id":sid,"term":term})
                self.assertEqual(c.execute(text("SELECT count(*) FROM offering WHERE nrc='001' AND snapshot_id IN (:a,:b)"), {"a":ids[0],"b":ids[1]}).scalar_one(), 2)
                for name in ('Docente Sintético A','Docente Sintético B'):
                    c.execute(text("INSERT INTO offering_instructor(snapshot_id,nrc,position,label) VALUES (:id,'001',:pos,:name)"), {"id":ids[0], "pos": 1 if name.endswith('A') else 2, "name":name})
                self.assertEqual(c.execute(text("SELECT count(*) FROM offering_instructor WHERE snapshot_id=:id"), {"id":ids[0]}).scalar_one(), 2)
                c.execute(text("UPDATE catalog_snapshot SET status='published' WHERE id=:id"), {"id":ids[0]})
                duplicate = c.execute(text("INSERT INTO catalog_snapshot(term_id,source,digest) VALUES ('SYN-A','synthetic',:digest) RETURNING id"), {"digest":"c"*64}).scalar_one()
                with self.assertRaises(IntegrityError), c.begin_nested():
                    c.execute(text("UPDATE catalog_snapshot SET status='published' WHERE id=:id"), {"id":duplicate})
                self.assertEqual(c.execute(text("SELECT status FROM catalog_snapshot WHERE id=:id"), {"id":ids[0]}).scalar_one(), 'published')
                with self.assertRaises(IntegrityError), c.begin_nested():
                    c.execute(text("INSERT INTO meeting(snapshot_id,nrc,day,start_minute,end_minute) VALUES (:id,'001',0,600,500)"), {"id":ids[0]})
                with self.assertRaises(IntegrityError), c.begin_nested():
                    c.execute(text("INSERT INTO offering(snapshot_id,term_id,nrc,course_code,raw) VALUES (:id,'SYN-B','002','SYN 102','{}')"), {"id":ids[0]})
            finally:
                tx.rollback()
