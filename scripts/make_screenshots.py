"""Capture the README images, demo GIF and social preview from a running app.

    streamlit run app/main.py --server.port 8599
    python scripts/make_screenshots.py
"""

import asyncio
import io
from pathlib import Path

from PIL import Image
from playwright.async_api import Browser, Page, async_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "screenshots"
URL = "http://localhost:8599"
QUESTION = "وش يقول الدليل عن التواريخ؟"


async def open_page(browser: Browser, phone: bool = False) -> Page:
    size = {"width": 390, "height": 844} if phone else {"width": 1366, "height": 768}
    context = await browser.new_context(viewport=size, locale="ar", timezone_id="Asia/Riyadh",
                                        device_scale_factor=2 if phone else 1.5)
    page = await context.new_page()
    await page.goto(URL)
    await page.wait_for_selector(".st-key-start .fine", timeout=30_000)
    await settle(page)
    return page


async def settle(page: Page) -> None:
    await page.wait_for_function("!document.querySelector('[data-testid=stSpinner]')", timeout=30_000)
    await page.mouse.move(2, 2)
    await page.evaluate("document.activeElement && document.activeElement.blur()")
    await page.wait_for_timeout(900)


async def open_sample(page: Page) -> None:
    await page.get_by_role("button", name="جرّب بملف جاهز").click()
    await page.wait_for_selector(".st-key-card")
    await settle(page)


async def click(page: Page, name: str) -> None:
    await page.locator(".st-key-chat").get_by_role("button", name=name, exact=True).click()
    await settle(page)


async def shoot(page: Page, name: str) -> bytes:
    data = await page.screenshot()
    image = Image.open(io.BytesIO(data)).convert("RGB").quantize(256, dither=Image.Dither.FLOYDSTEINBERG)
    image.save(OUT / f"{name}.png", optimize=True)
    return data


async def laptop(browser: Browser) -> None:
    """Work through the sample once, saving each step and the GIF."""
    page = await open_page(browser)
    frames = [(await shoot(page, "01-start"), 2200)]
    await open_sample(page)
    frames.append((await shoot(page, "02-agent-opening"), 3400))
    await click(page, "نفّذ")
    frames.append((await shoot(page, "03-fix-approval"), 3400))
    await click(page, "نفّذ")
    await page.locator("[data-testid=stChatInput] textarea").fill(QUESTION)
    await page.keyboard.press("Enter")
    await page.wait_for_selector(f".user:has-text('{QUESTION}')")
    await settle(page)
    frames.append((await shoot(page, "04-rule-answer"), 3600))
    await click(page, "نفّذ")
    frames.append((await page.screenshot(), 3000))
    await click(page, "2026-09-03")
    await click(page, "اتركها كما هي")
    await click(page, "نفّذ")
    frames.append((await page.screenshot(), 3000))
    await click(page, "اترك الباقي كله")
    frames.append((await shoot(page, "05-final-decision"), 3800))

    images = [Image.open(io.BytesIO(data)).convert("RGB").resize((1024, 576), Image.LANCZOS) for data, _ in frames]
    images = [im.quantize(256, method=Image.Quantize.MAXCOVERAGE, dither=Image.Dither.NONE) for im in images]
    images[0].save(ROOT / "docs" / "demo.gif", save_all=True, append_images=images[1:],
                   duration=[ms for _, ms in frames], loop=0, optimize=True)


async def phone(browser: Browser) -> None:
    page = await open_page(browser, phone=True)
    await open_sample(page)
    await shoot(page, "06-mobile-chat")
    await click(page, "نفّذ")
    await page.locator(".st-key-view button").nth(1).click()
    await settle(page)
    await shoot(page, "07-mobile-report")


async def social(browser: Browser) -> None:
    """The conversation itself, next to what it is for."""
    page = await open_page(browser)
    await open_sample(page)
    shot = Image.open(io.BytesIO(await page.locator(".st-key-chat").screenshot())).convert("RGB")
    buffer = io.BytesIO()
    shot.crop((0, 0, shot.width, int(shot.width * .77))).save(buffer, "PNG")

    card = await browser.new_page(viewport={"width": 1280, "height": 640})
    await card.goto(f"{URL}/_stcore/health")  # same origin, so the fonts load
    await card.route("**/chat.png", lambda route: route.fulfill(body=buffer.getvalue(), content_type="image/png"))
    fonts = "".join(f"@font-face{{font-family:Plex;font-weight:{w};src:url({URL}/app/static/fonts/IBMPlexSansArabic-{n}.woff2)}}"
                    for w, n in ((400, "Regular"), (700, "Bold")))
    await card.set_content(f"""<style>{fonts}
        body{{margin:0;font-family:Plex;background:#0E3329;color:#FBF7EC;width:1280px;height:640px;display:flex;
          align-items:center;gap:56px;padding:0 72px 0 0;box-sizing:border-box;direction:rtl;overflow:hidden}}
        div{{flex:none;width:430px}} h1{{font-size:92px;margin:0;line-height:1.3}} h2{{font-size:38px;margin:0 0 20px;line-height:1.5}}
        p{{font-size:22px;color:#D3DED5;margin:0;direction:ltr;text-align:right;line-height:1.6}}
        img{{width:680px;border-radius:14px;border:14px solid #F8F4EA;box-sizing:border-box}}</style>
        <div><h1>راصد</h1><h2>هل ملفك جاهز للنشر؟</h2>
        <p>An Arabic agent that fixes a dataset with you, one approved step at a time.</p></div><img src="{URL}/chat.png">""")
    await card.wait_for_load_state("networkidle")
    await card.evaluate("document.fonts.ready")
    await card.screenshot(path=ROOT / "docs" / "social-preview.png")


async def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        await asyncio.gather(laptop(browser), phone(browser), social(browser))
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
