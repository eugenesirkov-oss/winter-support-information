"""Responsive browser QA for the mobile-first winter support landing page.
Run after installing Playwright browsers: python -m playwright install chromium webkit
"""
import os
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
from local_site import local_site

sizes = [(320,568), (360,800), (375,667), (390,844), (412,915), (768,1024), (1280,800), (844,390)]
pages = ['/', '/privacy', '/terms', '/missing-page-for-qa']
selectors = '.nav-link, .button, footer a, .brand'

with local_site() as base, sync_playwright() as pw:
    for engine in ('chromium', 'webkit'):
        options = {'headless': True}
        if engine == 'chromium' and os.environ.get('CHROMIUM_EXECUTABLE'):
            options['executable_path'] = os.environ['CHROMIUM_EXECUTABLE']
        browser = getattr(pw, engine).launch(**options)
        try:
            for width, height in sizes:
                context = browser.new_context(viewport={'width': width, 'height': height}, reduced_motion='reduce', service_workers='block')
                try:
                    page = context.new_page()
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    for suffix in pages:
                        response = page.goto(base + suffix, wait_until='load')
                        expected = 404 if suffix == '/missing-page-for-qa' else 200
                        assert response.status == expected, (engine, width, suffix, response.status)
                        assert page.locator('html').get_attribute('lang') == 'uk'
                        assert page.locator('h1').count() == 1
                        assert page.locator('main#main[tabindex="-1"]').count() == 1
                        assert page.locator('.skip[href="#main"]').count() == 1
                        assert response.headers.get('content-security-policy')
                        geometry = page.evaluate("""(sel) => {
                          const width = document.documentElement.clientWidth;
                          const elements = [...document.querySelectorAll(sel)];
                          return {
                            overflow: document.documentElement.scrollWidth > width + 1,
                            out: elements.map(el => el.getBoundingClientRect()).filter(r => r.left < -1 || r.right > width + 1 || r.width < 1).length,
                            small: elements.filter(el => el.getBoundingClientRect().height < 47.5).length
                          };
                        }""", selectors)
                        assert not geometry['overflow'] and not geometry['out'], (engine, width, suffix, geometry)
                        assert geometry['small'] == 0, (engine, width, suffix, geometry)
                        page.keyboard.press('Tab')
                        assert page.evaluate("document.activeElement.classList.contains('skip')")
                        page.keyboard.press('Enter')
                        assert urlsplit(page.url).fragment == 'main'
                        assert page.evaluate("document.activeElement.id") == 'main'

                    page.goto(base + '/', wait_until='load')
                    assert page.locator('#lead-form').count() == 1
                    assert page.locator('#full-name').count() == 1
                    assert page.locator('#phone').count() == 1
                    assert page.locator('#consent').count() == 1
                    page.locator('#submit-btn').click()
                    assert 'Введіть ім' in page.locator('#form-status').inner_text()
                    page.locator('.hero-cta').click()
                    assert urlsplit(page.url).fragment == 'request'
                    page.goto(base + '/', wait_until='load')
                    page.locator('.nav-link').click()
                    assert urlsplit(page.url).fragment == 'official-info'
                    page.goto(base + '/privacy')
                    page.locator('header .brand').click()
                    assert urlsplit(page.url).path == '/'
                    assert not errors, errors
                    print(f'PASS {engine} {width}x{height}: responsive layout, no overflow, accessibility, form and navigation')
                finally:
                    context.close()
        finally:
            browser.close()
print('PASS browser QA matrix')
