"""Capture the README images, demo GIF and social preview from a running app.

    streamlit run app/main.py --server.port 8599
    python scripts/make_screenshots.py
"""

import asyncio
import io
import sys
from pathlib import Path

from PIL import Image
from playwright.async_api import Browser, Page, async_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "app")]
OUT = ROOT / "docs" / "screenshots"
URL = "http://localhost:8599"
STEPS = ((".st-key-result", "inspect"), (".conditions", "decision"), (".answer", "ask"), (".ticket", "report"))


async def open_page(browser: Browser, path: str = "", phone: bool = False) -> Page:
    size = {"width": 390, "height": 844} if phone else {"width": 1366, "height": 820}
    context = await browser.new_context(viewport=size, locale="ar", device_scale_factor=2 if phone else 1.5)
    page = await context.new_page()
    await page.goto(f"{URL}/{path}")
    await settle(page)
    return page


async def settle(page: Page) -> None:
    await page.wait_for_selector(".foot", timeout=30_000)
    await page.wait_for_function("!document.querySelector('[data-testid=stSpinner]')")
    await page.mouse.move(2, 2)
    await page.wait_for_timeout(1700)  # the dial finishes drawing


async def shoot(page: Page, name: str) -> None:
    await page.screenshot(path=OUT / f"{name}.png")


async def tour(browser: Browser) -> None:
    """Walk the guided tour once, saving each step and the GIF."""
    page = await open_page(browser)
    await shoot(page, "hero")
    frames = [(await page.screenshot(), 2600)]
    await page.get_by_role("button", name="ابدأ جولة سريعة").click()
    for i, (selector, name) in enumerate(STEPS):
        await page.wait_for_selector(selector)
        await settle(page)
        frames.append((await page.screenshot(), 1700))
        # Bring the result itself into view, below the sticky tour bar.
        await page.evaluate("""s => { const m = document.querySelector('[data-testid=stMain]');
            m.scrollTop += document.querySelector(s).getBoundingClientRect().top - 150; }""", selector)
        await page.wait_for_timeout(500)
        frames.append((await page.screenshot(), 2600))
        if i < len(STEPS) - 1:
            await page.get_by_role("button", name="الخطوة التالية").click()
    images = [Image.open(io.BytesIO(data)).convert("RGB").resize((960, 576), Image.LANCZOS) for data, _ in frames]
    images = [im.quantize(256, method=Image.Quantize.MAXCOVERAGE, dither=Image.Dither.NONE) for im in images]
    images[0].save(ROOT / "docs" / "demo.gif", save_all=True, append_images=images[1:],
                   duration=[ms for _, ms in frames], loop=0, optimize=True)


async def single(browser: Browser, path: str, name: str) -> None:
    await shoot(await open_page(browser, path), name)


async def pages_with_sample(browser: Browser) -> None:
    page = await open_page(browser, "inspect")
    await page.get_by_role("button", name="جرّب ملف البرامج التدريبية").click()
    await page.wait_for_selector(".st-key-result")
    await settle(page)
    await shoot(page, "inspect")
    await page.get_by_role("button", name="شوف قرار النشر").click()
    await page.wait_for_selector(".conditions")
    await settle(page)
    await shoot(page, "decision")


async def ask(browser: Browser) -> None:
    page = await open_page(browser, "ask")
    await page.get_by_text("كم نسبة الأخطاء المسموحة قبل النشر؟").first.click()
    await page.wait_for_selector(".answer")
    await settle(page)
    await shoot(page, "ask")


async def report(browser: Browser) -> None:
    page = await open_page(browser, "report")
    await page.get_by_text("برنامج ١٠٤٥ وصفه فاضي").click()
    await page.wait_for_timeout(700)
    await page.get_by_role("button", name="أرسل البلاغ").click()
    await page.wait_for_selector(".ticket")
    await settle(page)
    await shoot(page, "report")


async def phones(browser: Browser) -> None:
    page = await open_page(browser, phone=True)
    await shoot(page, "mobile-hero")
    await page.get_by_role("button", name="ابدأ جولة سريعة").click()
    await page.wait_for_selector(".st-key-result")
    await page.get_by_role("button", name="الخطوة التالية").click()
    await page.wait_for_selector(".conditions")
    await settle(page)
    await shoot(page, "mobile-decision")


async def social(browser: Browser) -> None:
    import ui
    from rasid.inspect import inspect_dataset, read_csv

    report = inspect_dataset(read_csv((ROOT / "data" / "training_programs.csv").read_bytes()))
    fonts = "".join(f"@font-face{{font-family:Plex;font-weight:{w};src:url({URL}/app/static/fonts/IBMPlexSansArabic-{n}.ttf)}}"
                    for w, n in ((400, "Regular"), (700, "Bold")))
    page = await browser.new_page(viewport={"width": 1280, "height": 640})
    await page.goto(f"{URL}/_stcore/health")  # same origin, so the fonts load
    await page.set_content(f"""<style>{(ROOT / 'app' / 'theme.css').read_text()}{fonts}
        body{{margin:0;font-family:Plex;background:#0E3329;color:#FBF7EC;width:1280px;height:640px;display:flex;
          align-items:center;justify-content:space-between;padding:0 84px;box-sizing:border-box;direction:rtl}}
        h1{{font-size:96px;margin:0;line-height:1.3}} h2{{font-size:42px;margin:4px 0 22px;font-weight:700;line-height:1.5}}
        body>div>p{{font-size:23px;color:#D3DED5;margin:0;direction:ltr;text-align:right;line-height:1.6}}
        .dial{{width:480px;max-width:480px;margin:0}} .key{{display:none}}</style>
        <div style="width:560px"><h1>راصد</h1><h2>هل ملفك جاهز للنشر؟</h2>
        <p>Arabic-first checks for open data:<br>quality, personal data, and a cited decision.</p></div>{ui.dial(report)}""")
    await page.wait_for_timeout(1800)
    await page.screenshot(path=ROOT / "docs" / "social-preview.png")


async def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        await asyncio.gather(tour(browser), pages_with_sample(browser), ask(browser), report(browser), phones(browser),
                             social(browser), single(browser, "performance", "performance"),
                             single(browser, "governance", "governance"))
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
