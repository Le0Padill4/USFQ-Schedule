"""Synthetic real-browser persistence test against the isolated Compose project."""
import os
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_web_cuentas import arrancar, registrar  # noqa: E402

project = os.environ.get('USFQ_E2E_COMPOSE_PROJECT', '')
if not re.fullmatch(r'usfq-u4-[a-z0-9-]+', project):
    raise SystemExit('Se requiere un proyecto de prueba usfq-u4-* explícito')
base, proc = arrancar()
if proc is not None:
    raise SystemExit('Se requiere USFQ_WEB_URL; no se usa adaptador en memoria')
user = 'demo.restart.' + secrets.token_hex(3)
password = secrets.token_urlsafe(24)
with sync_playwright() as pw:
    https_prueba = os.environ.get('USFQ_TEST_HTTPS') == '1'  # certificado autofirmado: acepta también el SW
    browser = pw.chromium.launch(args=['--ignore-certificate-errors'] if https_prueba else [])
    ctx = browser.new_context(ignore_https_errors=os.environ.get('USFQ_TEST_HTTPS') == '1')
    page = ctx.new_page()
    registrar(page, base, user, 'Reinicio', password)
    page.click("[data-carrera='1CMP']")
    for course in ('ESL 0001', 'ESL 0002', 'ESL 0003'):
        page.check(f"input[name=apr][value='{course}']")
    page.click('form#f-apr button[type=submit]')
    expect(page.get_by_role('heading', name='Hola, Reinicio')).to_be_visible()
    page.click('nav >> text=Generar')
    for code in ('ESP 1001', 'CMP 1001', 'MAT 1201', 'ECN 1001', 'MAT 1401'):
        page.select_option(f"select[name='m:{code}']", 'req')
    page.select_option("select[name='m:ESL 0004']", 'req')
    page.click('#btn-generar')
    expect(page.locator('.resultado').first).to_be_visible(timeout=60000)
    expect(page.locator('.resultado').first).to_contain_text('ESL 0004')
    page.locator("[data-guardar='1']").click()
    expect(page.locator("[data-guardar='1']")).to_have_text('Guardado')
    page.click('nav >> text=Mis horarios')
    page.locator('.lista a').first.click()
    expect(page.locator('#det')).to_contain_text('sigue siendo válido')
    subprocess.run(['docker', 'compose', '-p', project, '-f', 'compose.u4.yml', 'restart', 'postgres', 'api'],
                   check=True, stdin=subprocess.DEVNULL)
    for _ in range(45):
        try:
            page.reload(timeout=5000)
            expect(page.locator('#det')).to_contain_text('sigue siendo válido', timeout=5000)
            break
        except Exception:
            pass
        time.sleep(1)
    expect(page.locator('#det')).to_contain_text('sigue siendo válido', timeout=15000)
    page.click('#btn-salir')
    page.fill('input[name=usuario]', user)
    page.fill('input[name=password]', password)
    page.click('button[type=submit]')
    expect(page.get_by_role('heading', name='Hola, Reinicio')).to_be_visible()
    expect(page.locator('.stat').first).to_contain_text('3')
    page.click('nav >> text=Mis horarios')
    expect(page.locator('.lista')).to_contain_text('Generado')
    browser.close()
print('OK: sesión, progreso y horario tras reiniciar PostgreSQL y FastAPI')
