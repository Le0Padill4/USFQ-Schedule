"""Ráfagas HTTP de lectura, con perfiles sintéticos opcionales. Sin destinos configurables, únicamente PostgreSQL local sintético."""
import asyncio
import hashlib
import uuid
from contextlib import contextmanager
import json
import math
import os
import resource
import secrets
import socket
import subprocess
import sys
import time

import psycopg

GENERAR = sys.argv[1:] == ['--generar']


@contextmanager
def sesiones_sinteticas(db, cantidad):
    """Una cuenta efímera por cliente. Nunca usa credenciales externas."""
    plantilla = [(uuid.uuid4(), secrets.token_urlsafe(32), 'prueba.'+secrets.token_hex(5))
                 for _ in range(cantidad)]
    validaciones = [secrets.token_urlsafe(32) for _ in plantilla]
    with db.transaction(), db.cursor() as c:
        c.executemany("INSERT INTO app_user(id,username,password_hash) VALUES (%s,%s,'invalido')",
                      [(uid, nombre) for uid, _, nombre in plantilla])
        c.executemany("""INSERT INTO user_profile(user_id,nickname,career_code,curriculum_id,onboarding_completed)
                      SELECT %s,%s,'1CMP',curriculum_id,true FROM catalog_snapshot
                      WHERE source='synthetic' AND status='published' AND term_id='202620'""",
                      [(uid, nombre) for uid, _, nombre in plantilla])
        c.executemany("""INSERT INTO user_session(user_id,token_hash,csrf,expires_at)
                      VALUES (%s,%s,%s,now()+interval '5 minutes')""",
                      [(uid, hashlib.sha256(cookie.encode('ascii')).hexdigest(), csrf)
                       for (uid, cookie, _), csrf in zip(plantilla, validaciones)])
    try:
        yield [(cookie, nombre, csrf) for (_, cookie, nombre), csrf in zip(plantilla, validaciones)]
    finally:
        db.execute("DELETE FROM app_user WHERE id=ANY(%s)", ([uid for uid, _, _ in plantilla],))


async def medir(n, puerto, proceso, db, sesiones=None):
    inicio = asyncio.Event()
    ocupados = 0
    async def solicitud(i):
        nonlocal ocupados
        await inicio.wait()
        t = time.perf_counter()
        try:
            async with asyncio.timeout(40):
                lector, escritor = await asyncio.open_connection('127.0.0.1', puerto)
                try:
                    ruta, extra, marca = 'careers', '', b'1CMP'
                    if sesiones:
                        cookie, nombre, csrf = sesiones[i]
                        ruta = 'me/profile'
                        extra = f'Cookie: usfq_session={cookie}\r\n'
                        marca = nombre.encode('ascii')
                    metodo, cuerpo = 'GET', ''
                    if GENERAR:
                        ruta, metodo = 'schedules/generate', 'POST'
                        cuerpo = json.dumps(dict(periodo='202620', k=2, requeridas=[
                            'ESP 1001','MAT 1201','CMP 1001','ECN 1001','MAT 1401']))
                        extra += (f'Origin: https://localhost\r\nX-CSRF-Token: {csrf}\r\n'
                                  f'Content-Type: application/json\r\nContent-Length: {len(cuerpo)}\r\n')
                        marca = b'comprobante_puntaje'
                    escritor.write((f'{metodo} /api/v1/{ruta} HTTP/1.1\r\nHost: localhost\r\n'
                                    f'{extra}Connection: close\r\n\r\n{cuerpo}').encode('ascii'))
                    await escritor.drain()
                    datos = await lector.read()
                    if GENERAR and datos.startswith(b'HTTP/1.1 429 ') and b'SERVER_BUSY' in datos:
                        ocupados += 1
                        return None
                    assert datos.startswith(b'HTTP/1.1 200 ') and marca in datos
                finally:
                    escritor.close()
                    await escritor.wait_closed()
            return (time.perf_counter()-t)*1000
        except (OSError, AssertionError, TimeoutError):
            return None

    lote = asyncio.gather(*(solicitud(i) for i in range(n)))
    await asyncio.sleep(0)
    t = time.perf_counter()
    inicio.set()
    rss = conexiones = 0
    while not lote.done():
        mem = await asyncio.to_thread(subprocess.check_output, ['ps','-o','rss=','-p',str(proceso.pid)])
        rss = max(rss,int(mem))
        con = await asyncio.to_thread(lambda: db.execute(
            "select count(*) from pg_stat_activity where datname=current_database() and pid<>pg_backend_pid()"
        ).fetchone()[0])
        conexiones = max(conexiones,con)
        await asyncio.sleep(.025)
    valores = sorted(v for v in await lote if v is not None)
    def pct(p):
        return round(valores[math.ceil(len(valores)*p)-1],1) if valores else None
    return dict(clientes=n,correctas=len(valores),ocupados_429=ocupados,errores=n-len(valores)-ocupados,p50_ms=pct(.5),p95_ms=pct(.95),p99_ms=pct(.99),
                segundos=round(time.perf_counter()-t,2),rss_api_kib=rss,conexiones=conexiones)


def ejecutar(n, db, host, sesiones=None):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        sock.listen(2048)
        previo=resource.getrusage(resource.RUSAGE_CHILDREN)
        env=dict(os.environ,USFQ_ENVIRONMENT='test',VERCEL='0',USFQ_CATALOG_MODE='synthetic',USFQ_ACADEMIC_TERM='202620',
                 USFQ_DATABASE_URL=f'postgresql+psycopg://postgres@/carga?host={host}',
                 USFQ_RATE_SECRET=secrets.token_hex(32),USFQ_ALLOWED_ORIGIN='https://localhost',USFQ_LOG_LEVEL='WARNING')
        fd=sock.fileno()
        p=subprocess.Popen([sys.executable,'-m','uvicorn','api.main:app','--fd',str(fd),'--backlog','2048',
                            '--no-access-log'],env=env,pass_fds=(fd,),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            puerto=sock.getsockname()[1]
            with socket.create_connection(('127.0.0.1',puerto),timeout=12) as cliente:
                cliente.sendall(b'GET /api/v1/careers HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n')
                assert b'200 OK' in cliente.recv(200)
            resultado=asyncio.run(medir(n,puerto,p,db,sesiones))
        finally:
            p.terminate()
            p.wait(timeout=10)
        fin=resource.getrusage(resource.RUSAGE_CHILDREN)
        resultado['cpu_hijos_s']=round(fin.ru_utime+fin.ru_stime-previo.ru_utime-previo.ru_stime,3)
        print(json.dumps(resultado),flush=True)
        return resultado['errores']


if __name__=='__main__':
    host=os.environ['PGHOST']
    if not host.startswith('/') or not host.replace('/','').replace('.','').replace('-','').replace('_','').isalnum():
        raise SystemExit('Solo socket Unix local')
    with psycopg.connect(host=host,user='postgres',dbname='carga',autocommit=True) as db:
        if db.execute("select bool_and(source='synthetic') from catalog_snapshot").fetchone()!=(True,):
            raise SystemExit('Solo catálogo sintético')
        if sys.argv[1:] == ['--perfiles'] or GENERAR:
            with sesiones_sinteticas(db, 1000) as perfiles:
                sys.exit(bool(sum(ejecutar(n,db,host,perfiles) for n in (100,500,1000))))
        elif sys.argv[1:]:
            raise SystemExit('Solo se admite --perfiles o --generar')
        else:
            sys.exit(bool(sum(ejecutar(n,db,host) for n in (100,500,1000))))
