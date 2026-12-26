"""Read-only access to published catalogs; algorithms stay in services/domain."""
import threading
import time
from collections import OrderedDict

from sqlalchemy import text

CATALOG_SOURCES = ('synthetic', 'authorized')  # misma tupla que persistence.catalog_import

# Un snapshot publicado es inmutable: su catálogo de servicio se construye una vez por instancia
# y se reutiliza. La clave incluye la URL de la base (sin credenciales) y el digest del snapshot,
# así que una base recreada que reutilice el mismo id nunca recibe un catálogo ajeno.
_CACHE_MAXIMO = 2
_cache: "OrderedDict[tuple, object]" = OrderedDict()
_cache_lock = threading.Lock()
_build_locks = tuple(threading.Lock() for _ in range(8))


def limpiar_cache():
    with _cache_lock:
        _cache.clear()

class CatalogRepository:
    def __init__(self,engine): self.engine=engine

    def _rows(self,sql,**params):
        with self.engine.connect() as c: return [dict(row) for row in c.execute(text(sql),params).mappings()]

    def documents(self,term):
        rows=self._rows("SELECT c.raw AS mallas, s.raw AS oferta FROM catalog_snapshot s JOIN curriculum_snapshot c ON c.id=s.curriculum_id WHERE s.term_id=:term AND s.status='published'",term=term)
        if not rows: raise LookupError('CATALOGO_NO_PUBLICADO')
        return rows[0]['mallas'],rows[0]['oferta']

    def careers(self,term):
        return self._rows("SELECT c.code,c.title,c.modality FROM career c JOIN catalog_snapshot s ON s.curriculum_id=c.snapshot_id WHERE s.term_id=:term AND s.status='published' ORDER BY c.code",term=term)

    def courses(self,term,career):
        return self._rows("SELECT c.code,c.name,c.credits,c.semester,c.requirement,c.placeholder FROM curriculum_course c JOIN catalog_snapshot s ON s.curriculum_id=c.snapshot_id WHERE s.term_id=:term AND s.status='published' AND c.career_code=:career ORDER BY c.code",term=term,career=career)

    def prerequisites(self,term,career,code):
        return self._rows("SELECT c.requirement FROM curriculum_course c JOIN catalog_snapshot s ON s.curriculum_id=c.snapshot_id WHERE s.term_id=:term AND s.status='published' AND c.career_code=:career AND c.code=:code",term=term,career=career,code=code)

    def prerequisite_groups(self,term,career,code):
        rows=self._rows("SELECT a.group_position,a.code FROM requirement_alternative a JOIN catalog_snapshot s ON s.curriculum_id=a.snapshot_id WHERE s.term_id=:term AND s.status='published' AND a.career_code=:career AND a.course_code=:code ORDER BY a.group_position,a.position",term=term,career=career,code=code)
        groups={}
        for row in rows: groups.setdefault(row['group_position'],[]).append(row['code'])
        return list(groups.values())

    def search_courses(self,term,query):
        return self._rows("SELECT DISTINCT c.code,c.name,c.credits FROM curriculum_course c JOIN catalog_snapshot s ON s.curriculum_id=c.snapshot_id WHERE s.term_id=:term AND s.status='published' AND (position(lower(:query) in lower(c.code))>0 OR position(lower(:query) in lower(c.name))>0) ORDER BY c.code,c.name,c.credits LIMIT 100",term=term,query=query)

    def search_instructors(self,term,query):
        return self._rows("SELECT DISTINCT i.label FROM offering_instructor i JOIN catalog_snapshot s ON s.id=i.snapshot_id WHERE s.term_id=:term AND s.status='published' AND position(lower(:query) in lower(i.label))>0 ORDER BY i.label LIMIT 100",term=term,query=query)

    def offerings(self,term,course=None,nrc=None):
        return self._rows("SELECT o.nrc,o.course_code,o.credits,o.capacity,o.enrolled,o.component,o.link_raw,o.meeting_state,o.restriction_state FROM offering o JOIN catalog_snapshot s ON s.id=o.snapshot_id WHERE s.term_id=:term AND s.status='published' AND (CAST(:course AS text) IS NULL OR o.course_code=:course) AND (CAST(:nrc AS text) IS NULL OR o.nrc=:nrc) ORDER BY o.nrc",term=term,course=course,nrc=nrc)

    def instructors(self,term,nrc):
        return [r['label'] for r in self._rows("SELECT i.label FROM offering_instructor i JOIN catalog_snapshot s ON s.id=i.snapshot_id WHERE s.term_id=:term AND s.status='published' AND i.nrc=:nrc ORDER BY i.position",term=term,nrc=nrc)]

    def links(self,term,nrc):
        return [r['code'] for r in self._rows("SELECT l.code FROM offering_link l JOIN catalog_snapshot s ON s.id=l.snapshot_id WHERE s.term_id=:term AND s.status='published' AND l.nrc=:nrc ORDER BY l.position",term=term,nrc=nrc)]

    def meetings(self,term,nrc):
        return self._rows("SELECT m.day,m.start_minute,m.end_minute FROM meeting m JOIN catalog_snapshot s ON s.id=m.snapshot_id WHERE s.term_id=:term AND s.status='published' AND m.nrc=:nrc ORDER BY m.day,m.start_minute",term=term,nrc=nrc)

    def restrictions(self,term,nrc):
        result={}
        for row in self._rows("SELECT r.kind,r.value FROM offering_restriction r JOIN catalog_snapshot s ON s.id=r.snapshot_id WHERE s.term_id=:term AND s.status='published' AND r.nrc=:nrc ORDER BY r.kind,r.position",term=term,nrc=nrc): result.setdefault(row['kind'],[]).append(row['value'])
        return result

    def published_snapshot(self,term=None,source=None,connection=None):
        query = text(
            "SELECT id,term_id,curriculum_id,source,digest FROM catalog_snapshot WHERE status='published' "
            "AND (CAST(:term AS text) IS NULL OR term_id=:term) "
            "AND (CAST(:source AS text) IS NULL OR source=:source) ORDER BY created_at DESC,id DESC LIMIT 1"
        )
        params = {'term':term, 'source':source}
        if connection is not None:
            return connection.execute(query,params).mappings().first()
        with self.engine.connect() as connection:
            return connection.execute(query,params).mappings().first()

    def check_schema(self):
        """Falla si falta una columna que este código necesita (migración pendiente). Sin datos."""
        with self.engine.connect() as connection:
            connection.execute(text('SELECT offer_digest FROM catalog_snapshot WHERE false'))

    def curriculum_has_career(self,connection,curriculum,career):
        return connection.execute(text(
            'SELECT EXISTS (SELECT 1 FROM career WHERE snapshot_id=:id AND code=:career)'
        ), {'id':curriculum,'career':career}).scalar_one()

    def progress_codes(self,connection,curriculum,career):
        return set(connection.execute(text(
            'SELECT code FROM curriculum_course WHERE snapshot_id=:id AND career_code=:career '
            'UNION SELECT code FROM requirement_alternative WHERE snapshot_id=:id AND career_code=:career '
            "AND code !~ '^[A-Z]+>=[0-9]+$'"
        ), {'id':curriculum,'career':career}).scalars())

    def service_catalog(self,term):
        """Build the existing service types after the sanitized U1 tree is integrated."""
        from services.catalogo import Catalogo, construir_malla, construir_periodo
        mallas,oferta=self.documents(term)
        return self._build_service_catalog(mallas,oferta)

    def service_catalog_snapshot(self, snapshot_id, *, published_digest=None):
        # La lectura de publicación ya obtiene el digest. Los accesos históricos lo consultan aparte.
        if published_digest is None:
            digest = self._rows("SELECT digest FROM catalog_snapshot WHERE id=:id "
                                "AND status IN ('published','retired')", id=snapshot_id)
            if not digest:
                raise LookupError('CATALOGO_NO_DISPONIBLE')
            published_digest = digest[0]['digest']
        key = (self.engine.url.render_as_string(hide_password=True), snapshot_id, published_digest)
        with _build_locks[hash(key) % len(_build_locks)]:
            return self._cached_catalog(key, snapshot_id)

    def _cached_catalog(self, key, snapshot_id):
        with _cache_lock:
            if key in _cache:
                _cache.move_to_end(key)
                return _cache[key]
        rows=self._rows("SELECT c.raw AS mallas, s.raw AS oferta FROM catalog_snapshot s JOIN curriculum_snapshot c ON c.id=s.curriculum_id WHERE s.id=:id AND s.status IN ('published','retired')",id=snapshot_id)
        if not rows: raise LookupError('CATALOGO_NO_DISPONIBLE')
        inicio=time.perf_counter()
        catalogo=self._build_service_catalog(rows[0]['mallas'],rows[0]['oferta'])
        try:
            from api.observabilidad import registrar
            registrar('catalogo',cache='miss',snapshot=snapshot_id,construccion_ms=round((time.perf_counter()-inicio)*1000,1),
                      carreras=len(catalogo.mallas),secciones=sum(len(p.secciones) for p in catalogo.periodos.values()))
        except ImportError:  # el MCP puede ejecutarse sin el paquete de la API
            pass
        with _cache_lock:
            _cache[key]=catalogo
            _cache.move_to_end(key)
            while len(_cache)>_CACHE_MAXIMO: _cache.popitem(last=False)
        return catalogo

    def _build_service_catalog(self,mallas,oferta):
        from services.catalogo import catalogo_de_mallas, construir_periodo
        period=construir_periodo(oferta)
        return catalogo_de_mallas(mallas,{period.codigo:period})
