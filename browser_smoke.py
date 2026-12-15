"""Optional real-browser workflow check. Starts an isolated local server; no API calls."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import httpx
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parent


def main():
    with tempfile.TemporaryDirectory() as temp:
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        url = f'http://127.0.0.1:{port}'
        env = {**os.environ, 'DEMO_DB': str(Path(temp) / 'browser.sqlite3'), 'OPENAI_API_KEY': '', 'LLM_API_KEY': ''}
        process = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', str(port), '--no-access-log'], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        checks = []
        try:
            with httpx.Client(trust_env=False) as client:
                for _ in range(100):
                    try:
                        if client.get(url + '/health').status_code == 200:
                            break
                    except httpx.TransportError:
                        pass
                    time.sleep(.1)
                else:
                    raise RuntimeError('Local server did not start')
                assert client.get(url + '/docs').status_code == 200
                assert client.get(url + '/openapi.json').status_code == 200
                checks.append('live health, Swagger and OpenAPI endpoints')
            with sync_playwright() as p:
                browser = p.chromium.launch(channel=os.getenv('BROWSER_CHANNEL', 'chrome'), headless=True)
                page = browser.new_page(viewport={'width': 1440, 'height': 1100}, device_scale_factor=1)
                errors = []
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.goto(url)
                page.locator('.alert').filter(has_text='A-101').click()
                expect(page.locator('#chart svg')).to_be_visible()
                page.locator('#run').click()
                expect(page.locator('#review-state')).to_have_text('READY FOR HUMAN REVIEW')
                expect(page.locator('.claim')).to_have_count(3)
                expect(page.locator('[data-run]')).to_have_count(1)
                page.locator('.citation').first.click()
                assert page.evaluate('location.hash').startswith('#source-')
                page.locator('#acknowledge').click()
                expect(page.locator('#human-state')).to_have_text('acknowledged')
                checks.append('normal review, real chart, citation navigation and persisted acknowledgment')
                page.locator('#challenge').check()
                page.locator('#run').click()
                expect(page.locator('.rejected')).to_contain_text('E-999')
                checks.append('unsupported-claim demonstration')
                page.locator('#mode').select_option('llm')
                page.locator('#run').click()
                expect(page.locator('.notice')).to_contain_text('fallback')
                checks.append('visible LLM fallback')
                page.locator('#mode').select_option('extractive')
                page.locator('#challenge').uncheck()
                page.locator('#facility').select_option('south')
                page.locator('.alert').filter(has_text='A-103').click()
                page.locator('#run').click()
                expect(page.locator('.flag')).to_contain_text(['conflicting observations'])
                expect(page.locator('#chart circle')).to_have_count(2)
                screenshots = ROOT / 'docs' / 'screenshots'
                screenshots.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(screenshots / 'dashboard-desktop.png'), full_page=False)
                checks.append('conflicting observations preserved and desktop screenshot')
                page.locator('.alert').filter(has_text='A-104').click()
                page.locator('#run').click()
                expect(page.locator('#result')).to_contain_text('No usable evidence')
                expect(page.locator('#chart')).to_contain_text('No recorded observations')
                checks.append('missing evidence and chart empty states')
                page.locator('#patient').select_option('P-108')
                expect(page.locator('.alert')).to_have_count(1)
                page.locator('.alert').click()
                page.locator('#run').click()
                expect(page.locator('#result')).to_contain_text('invalid units')
                checks.append('patient filter and invalid-unit warning')
                page.set_viewport_size({'width': 390, 'height': 844})
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.screenshot(path=str(screenshots / 'dashboard-mobile.png'), full_page=True)
                checks.append('mobile layout without horizontal page overflow')
                page.route('**/api/facilities/south/alerts/A-108/review?**', lambda route: route.fulfill(status=503, content_type='application/json', body='{}'))
                page.locator('#run').click()
                expect(page.locator('#result')).to_have_class('error')
                expect(page.locator('#run')).to_be_enabled()
                checks.append('API error state and retry availability')
                assert not errors, errors
                browser.close()
            print(json.dumps({'status': 'passed', 'checks': checks, 'browser_errors': errors}, indent=2))
        finally:
            process.terminate()
            process.wait(timeout=15)


if __name__ == '__main__':
    main()
