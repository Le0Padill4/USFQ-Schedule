"""Verify a stale session response cannot replace an in-progress registration form."""
import os
import time

from playwright.sync_api import expect, sync_playwright

base = os.environ.get('USFQ_WEB_URL')
if not base:
    raise SystemExit('USFQ_WEB_URL debe apuntar al backend real de prueba')
with sync_playwright() as pw:
    https_prueba = os.environ.get('USFQ_TEST_HTTPS') == '1'  # certificado autofirmado: acepta también el SW
    browser = pw.chromium.launch(args=['--ignore-certificate-errors'] if https_prueba else [])
    context = browser.new_context(ignore_https_errors=os.environ.get('USFQ_TEST_HTTPS') == '1')
    page = context.new_page()
    page.add_init_script("""(() => {
      const original = window.fetch;
      let calls = 0;
      window.fetch = async (...args) => {
        if (String(args[0]).includes('/api/v1/auth/session')) {
          calls += 1;
          const delay = calls === 1 ? 1500 : 100;
          const result = await original(...args);
          await new Promise(resolve => setTimeout(resolve, delay));
          return result;
        }
        return original(...args);
      };
    })();""")
    page.goto(base + '/#/entrar', wait_until='domcontentloaded')
    page.wait_for_timeout(200)
    page.evaluate("location.hash = '#/registro'")
    expect(page.get_by_role('heading', name='Crea tu cuenta')).to_be_visible(timeout=10000)
    page.fill('input[name=usuario]', 'synthetic.race')
    page.evaluate("window.dispatchEvent(new HashChangeEvent('hashchange'))")
    time.sleep(2)
    expect(page.get_by_role('heading', name='Crea tu cuenta')).to_be_visible()
    expect(page.locator('input[name=usuario]')).to_have_value('synthetic.race')
    browser.close()
print('OK: una respuesta anterior no reemplaza el formulario activo')
