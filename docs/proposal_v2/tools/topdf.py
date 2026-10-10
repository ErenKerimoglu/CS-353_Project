import asyncio, sys
sys.path.insert(0,'/tmp/claude-0/er')
import layout as L
from playwright.async_api import async_playwright
W,H = L.CANVAS
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page()
        svg = open('/tmp/claude-0/er/er.svg').read()
        await pg.set_content(f'<html><head><style>@page{{size:{W}px {H}px;margin:0}}body{{margin:0}}</style></head><body>{svg}</body></html>')
        await pg.pdf(path='/tmp/claude-0/er/er_diagram.pdf', width=f'{W}px', height=f'{H}px', print_background=True, page_ranges='1')
        await b.close()
asyncio.run(main())
