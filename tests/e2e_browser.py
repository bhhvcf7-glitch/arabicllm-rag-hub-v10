"""End-to-end UI smoke; run after playwright install chromium."""
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from playwright.sync_api import sync_playwright, expect

def main():
    with tempfile.TemporaryDirectory() as data:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        url=f"http://127.0.0.1:{port}"
        server=subprocess.Popen(
            [sys.executable,"-m","uvicorn","raghub.main:app","--host","127.0.0.1","--port",str(port)],
            env={**os.environ,"RAG_DATA_DIR":data,"RAG_EMBEDDING":"offline","RAG_API_KEY":"","RAG_OLLAMA_MODEL":""}
        )
        try:
            for _ in range(100):
                try:
                    urllib.request.urlopen(url+"/health",timeout=1).close()
                    break
                except OSError:
                    time.sleep(.1)
            else:
                raise RuntimeError("server not ready")
            with sync_playwright() as p:
                browser=p.chromium.launch(headless=True)
                page=browser.new_page(viewport={"width":1440,"height":1000}, locale="ar-SA")
                errors=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.goto(url)
                page.locator("#demo").click()
                expect(page.locator("#toast")).to_contain_text("جاهزة")
                page.locator("#question").fill("كم مدة الإجازة السنوية؟")
                page.locator("#ask-button").click()
                expect(page.locator(".answer-text")).to_contain_text("30")
                page.get_by_text("عرض النص الكامل ←").first.click()
                expect(page.locator("#source-dialog")).to_be_visible()
                expect(page.locator("#dialog-text")).to_contain_text("إجازة سنوية")
                page.locator("#close-dialog").click()
                page.locator("[data-view=analytics]").click()
                expect(page.locator("#coverage")).to_be_visible()
                page.locator("[data-view=docs]").click()
                expect(page.locator("#doc-rows tr")).to_have_count(3)
                page.locator("#files").set_input_files({"name":"new.txt","mimeType":"text/plain","buffer":"وثيقة اختبار واجهة".encode()})
                expect(page.locator("#doc-rows tr")).to_have_count(4)
                page.locator("[data-view=search]").click()
                page.locator("#question").fill("ما عدد أقمار كوكب زحل؟")
                page.locator("#ask-button").click()
                expect(page.locator(".answer-text")).to_contain_text("لم أجد أدلة كافية")
                page.set_viewport_size({"width":390,"height":844})
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "mobile overflow"
                assert not errors,errors
                browser.close()
                print("Browser smoke passed: demo, query, evidence dialog, analytics, upload, refusal, mobile layout")
        finally:
            server.terminate()
            server.wait(timeout=10)

if __name__=="__main__":
    main()
