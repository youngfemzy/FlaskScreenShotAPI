#!/usr/bin/env python3

import asyncio
from playwright.async_api import async_playwright

async def test_screenshot():
    print("Testing Playwright...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.set_viewport_size({'width': 1280, 'height': 720})
        await page.goto('https://example.com')
        await page.screenshot(path='/tmp/test.png')
        await browser.close()
        print("Screenshot saved to /tmp/test.png")

if __name__ == "__main__":
    asyncio.run(test_screenshot())