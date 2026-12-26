"""Explicit, bounded retention maintenance for expired authentication records."""
import os
from sqlalchemy import create_engine, text

def purge_expired(engine):
    with engine.begin() as c:
        if c.execute(text("SELECT to_regclass('schedule_share') IS NOT NULL")).scalar_one():
            c.execute(text("DELETE FROM schedule_share WHERE expires_at <= now()"))
            c.execute(text("DELETE FROM daily_activity WHERE day < (now() AT TIME ZONE 'UTC')::date-29"))
        sessions=c.execute(text('DELETE FROM user_session WHERE expires_at < now()')).rowcount
        attempts=c.execute(text("DELETE FROM login_attempt WHERE attempted_at < now()-interval '24 hours'")).rowcount
    return sessions,attempts

def main():
    url=os.environ.get('USFQ_DATABASE_URL','')
    if not url.startswith('postgresql+psycopg://'): raise SystemExit('URL PostgreSQL requerida')
    engine=create_engine(url,hide_parameters=True)
    try:
        sessions,attempts=purge_expired(engine)
        print(f'Sesiones expiradas: {sessions}; intentos vencidos: {attempts}')
    finally: engine.dispose()

if __name__=='__main__': main()
