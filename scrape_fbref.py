import asyncio
from playwright.async_api import async_playwright

async def get_html(
    url: str,
    *,
    headless: bool = True,
    timeout_ms: int = 120000,
    wait_until: str = "domcontentloaded",
) -> str:
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        context = await browser.new_context(
            viewport={"width": 1280, "height": 720},
            locale="en-US",
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
        )
        page = await context.new_page()

        await page.goto(url, wait_until=wait_until, timeout=timeout_ms)

        # Optional: wait a moment for JS-rendered bits
        await page.wait_for_timeout(1500)

        html = await page.content()
        await context.close()
        await browser.close()
        return html

if __name__ == "__main__":
    url = "https://fbref.com/en/comps/9/Premier-League-Stats"
    html = asyncio.run(get_html(url))
    
    #print("HTML length:", len(html))
    #file with name -fbref_premier_league.html- will be saved in same directory and it contains html

"""
    with open("fbref_premier_league.html", "w", encoding="utf-8") as f:
        f.write(html)

    print("Saved HTML -> fbref_premier_league.html")
    print("Preview:\n", html[:500])
    #Check if html file is a string
    print(type(html))
"""