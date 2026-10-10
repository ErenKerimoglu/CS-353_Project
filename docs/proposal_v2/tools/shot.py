import sys, asyncio
from playwright.async_api import async_playwright
async def main(svg, png, scale):
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(device_scale_factor=float(scale))
        await pg.goto('file://' + svg)
        el = await pg.query_selector('svg')
        await el.screenshot(path=png)
        await b.close()
asyncio.run(main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else 1))
