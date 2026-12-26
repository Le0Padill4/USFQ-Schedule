"""Ráfagas HTTP de solo lectura. Sin destinos configurables, únicamente PostgreSQL local sintético."""
import asyncio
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


async def medir(n, puerto, proceso, db):
    inicio = asyncio.Event()
    async def solicitud():
        await inicio.wait()
        t = time.perf_counter()
        try:
            async with asyncio.timeout(40):
                lector, escritor = await asyncio.open_connection('127.0.0.1', puerto)
                try:
                    escritor.write(b'GET /api/v1/careers HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n')
                    await escritor.drain()
                    datos = await lector.read()
                    assert datos.startswith(b'HTTP/1.1 200 ') and b'1CMP' in datos
                finally:
                    escritor.close()
                    await escritor.wait_closed()
            return (time.perf_counter()-t)*1000
        except (OSError, AssertionError, TimeoutError):
            return None

    lote = asyncio.gather(*(solicitud() for _ in range(n)))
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
    return dict(clientes=n,errores=n-len(valores),p50_ms=pct(.5),p95_ms=pct(.95),p99_ms=pct(.99),
                segundos=round(time.perf_counter()-t,2),rss_api_kib=rss,conexiones=conexiones)


def ejecutar(n, db, host):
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
            resultado=asyncio.run(medir(n,puerto,p,db))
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
        sys.exit(bool(sum(ejecutar(n,db,host) for n in (100,500,1000))))
