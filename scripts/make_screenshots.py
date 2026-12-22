"""Capture the README images, demo GIF and social preview from a running app.

    streamlit run app/main.py --server.port 8599
    python scripts/make_screenshots.py
"""

import asyncio
import io
import tempfile
from pathlib import Path

from PIL import Image
from playwright.async_api import Browser, Page, async_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "screenshots"
URL = "http://localhost:8599"
NOTE = "برنامج ١٠٤٥ خانة المدينة فيه فاضية، كمّلوها"


async def open_page(browser: Browser, phone: bool = False) -> Page:
    size = {"width": 390, "height": 844} if phone else {"width": 1366, "height": 820}
    context = await browser.new_context(viewport=size, locale="ar", timezone_id="Asia/Riyadh", accept_downloads=True,
                                        device_scale_factor=2 if phone else 1.5)
    page = await context.new_page()
    await page.goto(URL)
    await page.wait_for_selector(".st-key-start .fine", timeout=30_000)
    await settle(page)
    return page


async def settle(page: Page) -> None:
    await page.wait_for_function("!document.querySelector('[data-testid=stSpinner]')", timeout=30_000)
    await page.mouse.move(2, 2)
    await page.wait_for_timeout(900)


async def open_sample(page: Page) -> None:
    await page.get_by_role("button", name="جرّب بملف جاهز").click()
    await page.wait_for_selector(".st-key-download")
    await settle(page)


async def scroll_to(page: Page, selector: str, gap: int = 24) -> None:
    await page.evaluate("""([s, gap]) => { const m = document.querySelector('[data-testid=stMain]');
        m.scrollTop += document.querySelector(s).getBoundingClientRect().top - gap; }""", [selector, gap])
    await page.wait_for_timeout(500)


async def shoot(page: Page, name: str) -> bytes:
    return await page.screenshot(path=OUT / f"{name}.png")


async def laptop(browser: Browser) -> None:
    """Walk through the whole product once, saving each step and the GIF."""
    page = await open_page(browser)
    frames = [(await shoot(page, "start"), 2400)]
    await open_sample(page)
    frames.append((await shoot(page, "report"), 3400))
    await scroll_to(page, ".st-key-fixes", 90)
    frames.append((await shoot(page, "fixes"), 3000))
    await scroll_to(page, ".stApp", 0)
    await page.get_by_role("button", name="نشرنا ملف وطلع فيه أرقام جوالات").click()
    await page.wait_for_selector(".answer")
    await settle(page)
    frames.append((await shoot(page, "ask"), 3200))
    await page.locator(".st-key-add_note textarea").fill(NOTE)
    await page.get_by_role("button", name="أضفها").click()
    await page.wait_for_selector(".note")
    await settle(page)
    await scroll_to(page, ".st-key-note_0", 420)
    frames.append((await shoot(page, "note"), 3200))
    await exported(page)
    await page.get_by_role("button", name="شاهد التقرير بعد إصلاح الملف").click()
    await page.wait_for_selector("h1.ready")
    await settle(page)
    await scroll_to(page, ".stApp", 0)
    frames.append((await shoot(page, "ready"), 3000))

    images = [Image.open(io.BytesIO(data)).convert("RGB").resize((960, 576), Image.LANCZOS) for data, _ in frames]
    images = [im.quantize(256, method=Image.Quantize.MAXCOVERAGE, dither=Image.Dither.NONE) for im in images]
    images[0].save(ROOT / "docs" / "demo.gif", save_all=True, append_images=images[1:],
                   duration=[ms for _, ms in frames], loop=0, optimize=True)


async def exported(page: Page) -> None:
    async with page.expect_download() as download:
        await page.get_by_role("button", name="نزّل التقرير").click()
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "report.html"
        await (await download.value).save_as(file)
        sheet = await page.context.new_page()
        await sheet.set_viewport_size({"width": 900, "height": 1160})
        await sheet.goto(file.as_uri())
        await sheet.evaluate("document.fonts.ready")
        await shoot(sheet, "exported-report")
        await sheet.close()


async def phone(browser: Browser) -> None:
    page = await open_page(browser, phone=True)
    await shoot(page, "mobile-start")
    await open_sample(page)
    await shoot(page, "mobile-report")
    await scroll_to(page, ".st-key-fixes")
    await shoot(page, "mobile-fixes")


async def social(browser: Browser) -> None:
    """The report itself, next to the question it answers."""
    page = await open_page(browser)
    await open_sample(page)
    paper = await page.locator(".st-key-paper").bounding_box()
    shot = Image.open(io.BytesIO(await page.screenshot())).convert("RGB")
    scale = 1.5
    shot = shot.crop([round(v * scale) for v in (paper["x"], paper["y"], paper["x"] + paper["width"], 820)])
    buffer = io.BytesIO()
    shot.save(buffer, "PNG")

    card = await browser.new_page(viewport={"width": 1280, "height": 640})
    await card.goto(f"{URL}/_stcore/health")  # same origin, so the fonts load
    await card.route("**/paper.png", lambda route: route.fulfill(body=buffer.getvalue(), content_type="image/png"))
    fonts = "".join(f"@font-face{{font-family:Plex;font-weight:{w};src:url({URL}/app/static/fonts/IBMPlexSansArabic-{n}.woff2)}}"
                    for w, n in ((400, "Regular"), (700, "Bold")))
    await card.set_content(f"""<style>{fonts}
        body{{margin:0;font-family:Plex;background:#0E3329;color:#FBF7EC;width:1280px;height:640px;display:flex;
          align-items:center;gap:56px;padding:0 72px 0 0;box-sizing:border-box;direction:rtl;overflow:hidden}}
        div{{flex:none;width:430px}} h1{{font-size:92px;margin:0;line-height:1.3}} h2{{font-size:38px;margin:0 0 20px;line-height:1.5}}
        p{{font-size:22px;color:#D3DED5;margin:0;direction:ltr;text-align:right;line-height:1.6}}
        img{{width:660px;align-self:flex-start;margin-top:72px;border-radius:6px}}</style>
        <div><h1>راصد</h1><h2>هل ملفك جاهز للنشر؟</h2>
        <p>Arabic-first checks for open data: quality, personal data, and a cited decision.</p></div><img src="{URL}/paper.png">""")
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
