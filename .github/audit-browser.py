from pathlib import Path
import re
import shutil
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

BASE = 'http://127.0.0.1:8000'
WIDTHS = (360, 430, 768, 1024, 1440)
PAGES = sorted(Path.cwd().glob('*.html'))
EVIDENCE = Path('audit-output')
EVIDENCE.mkdir(exist_ok=True)
NAV_WIDTH = 1024


def check_layouts(browser):
    errors = []
    found_sources = {}
    for width in WIDTHS:
        context = browser.new_context(viewport={'width': width, 'height': 900}, reduced_motion='reduce')
        page = context.new_page()
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('response', lambda response: errors.append(f'{response.status} {response.url}') if response.status >= 400 else None)
        for file in PAGES:
            page.goto(f'{BASE}/{file.name}')
            data = page.evaluate("""async () => {
              const images = [...document.images];
              for (const img of images) {
                img.loading = 'eager';
              }
              await Promise.all(images.map(img => img.decode()));
              const style = selector => {
                const element = document.querySelector(selector);
                return element ? getComputedStyle(element) : null;
              };
              return {
                width: document.documentElement.clientWidth,
                scrollWidth: document.documentElement.scrollWidth,
                headings: document.querySelectorAll('h1').length,
                labels: [...document.querySelectorAll('input, select, textarea')].every(el => el.labels.length),
                alt: images.every(img => img.alt.trim()),
                image: images.length ? new URL(images[0].currentSrc).pathname.split('/').pop() : null,
                productColumns: style('.product-grid')?.gridTemplateColumns.split(' ').length,
                formColumns: style('.form-grid')?.gridTemplateColumns.split(' ').length,
                specDisplay: style('.product-specs')?.display,
                comparisonOverflow: document.querySelector('.compare-table')?.parentElement.scrollWidth >
                  document.querySelector('.compare-table')?.parentElement.clientWidth,
              };
            }""")
            case = f'{file.name}, {width}px'
            assert data['width'] == width == data['scrollWidth'], (case, data)
            assert data['headings'] == 1 and data['labels'] and data['alt'], (case, data)
            if width < NAV_WIDTH:
                expect(page.locator('.menu-toggle')).to_be_visible()
                expect(page.locator('#primary-nav')).to_be_hidden()
            else:
                expect(page.locator('.menu-toggle')).to_be_hidden()
                expect(page.locator('#primary-nav')).to_be_visible()
            if file.name in ('order.html', 'contacts.html'):
                assert data['formColumns'] == (2 if width >= 768 else 1), (case, data)
            if file.name == 'catalog.html':
                assert data['productColumns'] == (1 if width < 672 else 2 if width < 1280 else 3), (case, data)
            if file.name.startswith('product'):
                assert data['specDisplay'] == ('table' if width >= 768 else 'block'), (case, data)
                assert 'rowheader' in page.locator('.product-specs').aria_snapshot(), case
            if file.name == 'compare.html':
                assert data['comparisonOverflow'] == (width < 600), (case, data)
            if file.name == 'index.html':
                found_sources[width] = data['image']
                if width in (360, 1440):
                    page.screenshot(path=EVIDENCE / f'home-{width}.png')
            if width == 360 and file.name in ('catalog.html', 'product.html', 'order.html', 'contacts.html'):
                page.screenshot(path=EVIDENCE / f'{file.stem}-{width}.png')
        context.close()
        print(f'{width}px: проверены {len(PAGES)} страниц', flush=True)
    assert not errors, errors
    assert found_sources[360] == 'cpu-342.webp' and found_sources[1440] == 'cpu-456.webp', found_sources
    print('Изображения hero:', found_sources, flush=True)


def check_interactions(browser):
    context = browser.new_context(viewport={'width': 360, 'height': 780}, reduced_motion='reduce')
    page = context.new_page()
    page.goto(f'{BASE}/index.html')
    page.keyboard.press('Tab')
    expect(page.get_by_text('Перейти к содержимому')).to_be_focused()
    page.keyboard.press('Enter')
    expect(page.locator('main')).to_be_focused()
    toggle = page.get_by_role('button', name='Меню')
    toggle.focus()
    page.keyboard.press('Enter')
    expect(toggle).to_have_attribute('aria-expanded', 'true')
    page.keyboard.press('Tab')
    expect(page.locator('#primary-nav').get_by_role('link', name='Главная')).to_be_focused()
    page.keyboard.press('Escape')
    expect(toggle).to_be_focused()
    expect(toggle).to_have_attribute('aria-expanded', 'false')
    toggle.click()
    page.locator('#primary-nav').get_by_role('link', name='Каталог').focus()
    page.set_viewport_size({'width': 1024, 'height': 780})
    expect(page.locator('#primary-nav')).to_be_visible()
    page.set_viewport_size({'width': 360, 'height': 780})
    expect(toggle).to_be_focused()
    expect(page.locator('#primary-nav')).to_be_hidden()

    page.goto(f'{BASE}/catalog.html')
    panel = page.locator('#catalog-filters')
    controls = page.locator('#filter-form')
    visible_cards = page.locator('[data-price]:visible')
    panel.locator('summary').click()
    price = page.get_by_label('Цена до, ₽')
    price.fill('10000')
    page.get_by_label('Только в наличии').check()
    expect(controls.get_by_role('button', name='Применить')).to_be_enabled()
    controls.get_by_role('button', name='Применить').click()
    expect(visible_cards).to_have_count(2)
    expect(page.locator('#catalog-title')).to_be_focused()
    expect(page.locator('#catalog-count')).to_have_text('Найдено товаров: 2')
    page.locator('.catalog-sidebar').get_by_role('link', name='Видеокарты').click()
    expect(visible_cards).to_have_count(6)
    panel.locator('summary').click()
    price.fill('1')
    controls.get_by_role('button', name='Применить').click()
    expect(page.get_by_text('Нет товаров с такими параметрами.')).to_be_visible()
    page.get_by_role('button', name='Показать все товары').click()
    expect(visible_cards).to_have_count(6)
    expect(page.locator('#catalog-title')).to_be_focused()

    page.goto(f'{BASE}/product-gpu.html')
    dialog_trigger = page.locator('main [data-open-dialog]').first
    dialog_trigger.focus()
    page.keyboard.press('Enter')
    dialog = page.get_by_role('dialog')
    expect(dialog).to_be_visible()
    expect(dialog.get_by_role('button', name='Закрыть окно')).to_be_focused()
    page.keyboard.press('Tab')
    expect(dialog.get_by_role('link', name='Перейти к форме')).to_be_focused()
    page.keyboard.press('Escape')
    expect(dialog).to_be_hidden()
    expect(dialog_trigger).to_be_focused()

    page.locator('.product-detail__copy a[href^="order.html"]').click()
    expect(page.locator('#product')).to_have_value('gpu')
    submit = page.get_by_role('button', name='Проверить и продолжить')
    submit.click()
    expect(page.locator('#name')).to_be_focused()
    page.locator('#name').fill('Учебный пользователь')
    page.locator('#email').fill('student@example.com')
    page.locator('#phone').fill('123')
    page.locator('#agreement').check()
    submit.click()
    expect(page.locator('#phone')).to_be_focused()
    page.locator('#phone').fill('+79000000000')
    page.locator('#comment').fill('Вымышленный комментарий')
    submit.click()
    expect(page).to_have_url(re.compile(r'/thanks\.html'))
    assert parse_qs(urlsplit(page.url).query) == {'product':['gpu'], 'contact':['email'], 'agreement':['yes']}

    page.goto(f'{BASE}/contacts.html')
    page.locator('#feedback-name').fill('Учебный пользователь')
    page.locator('#feedback-email').fill('student@example.com')
    page.locator('#feedback-message').fill('Тестовое сообщение')
    page.get_by_role('button', name='Проверить сообщение').click()
    expect(page.locator('#feedback-status')).to_have_text('Поля заполнены корректно. Проверка завершена.')
    expect(page.locator('#feedback-message')).to_be_empty()

    no_js = browser.new_page(java_script_enabled=False, viewport={'width': 360, 'height': 780})
    no_js.goto(f'{BASE}/catalog.html')
    expect(no_js.locator('#primary-nav')).to_be_visible()
    expect(no_js.locator('[data-price]')).to_have_count(6)
    expect(no_js.locator('#catalog-filters')).to_be_hidden()
    context.close()
    print('Проверены клавиатурная навигация, фильтры, модальное окно и обе формы.', flush=True)


if __name__ == '__main__':
    with sync_playwright() as playwright:
        chrome = shutil.which('google-chrome') or shutil.which('chromium')
        browser = playwright.chromium.launch(executable_path=chrome, args=['--no-sandbox'])
        check_layouts(browser)
        check_interactions(browser)
        browser.close()
