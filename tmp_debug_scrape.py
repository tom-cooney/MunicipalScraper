import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=['--disable-blink-features=AutomationControlled'])
        context = await browser.new_context(user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36', viewport={'width': 1440, 'height': 900})
        page = await context.new_page()
        await page.goto('https://www.civicinfo.bc.ca/municipalities', wait_until='domcontentloaded', timeout=30000)
        await page.wait_for_timeout(2000)
        print('TITLE', await page.title())
        print('BODY contains Municipalities?', 'Municipalities' in await page.text_content('body'))
        items = await page.locator('li').evaluate_all('''
        (elements) => elements.map((el) => {
            const anchors = Array.from(el.querySelectorAll('a'));
            return {
                hrefs: anchors.map((a) => a.getAttribute('href') || '').filter(Boolean),
                texts: anchors.map((a) => (a.textContent || '').trim()).filter(Boolean),
                text: (el.textContent || '').trim()
            };
        })
        ''')
        print('LI COUNT', len(items))
        for idx, item in enumerate(items[:20]):
            if item['hrefs']:
                print(idx, item['hrefs'][:3], item['texts'][:3], '...')
        print('Content snippet', (await page.content())[:4000])
        await browser.close()

asyncio.run(main())
