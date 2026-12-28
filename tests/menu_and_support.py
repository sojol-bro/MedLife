"""Run with Playwright against a freshly seeded local demo only."""

import os
from playwright.sync_api import sync_playwright
import time

with sync_playwright() as p:
    b = p.chromium.launch(headless=True)

    def new():
        t = b.new_page(viewport={"width": 1440, "height": 920})
        t.set_default_timeout(5500)
        t.on("pageerror", lambda e: print("Error", str(e), flush=True))
        t.goto("http://127.0.0.1:5173/", wait_until="networkidle")
        return t

    t = new()
    t.locator("#nav-0").hover()
    t.wait_for_timeout(450)

    for i in range(4):
        t.locator("#nav-" + str(i)).hover()
        t.wait_for_timeout(400)
        box = t.locator("#panel-" + str(i)).bounding_box()
        assert box and box["width"] == 1440 and box["x"] == 0, box
    t.keyboard.press("Escape")
    t.locator("#nav-0").press("ArrowDown")
    t.wait_for_timeout(200)
    assert t.evaluate("document.activeElement.tagName") == "A"
    t.keyboard.press("Escape")
    t.locator("#nav-0").click()
    t.locator(".megaPanel").get_by_text("General Medicine", exact=True).last.click()
    t.locator(".cards article").first.wait_for()
    assert t.locator(".cards article").count() == 1
    t.set_viewport_size({"width": 375, "height": 818})
    t.get_by_label("Menu", exact=True).click()
    t.locator("#nav-1").click()

    t.locator("#panel-1").get_by_text("Blood glucose", exact=True).click()
    t.get_by_text("Blood sample · GLU").wait_for()
    print("Menus pass", flush=True)

    def login(t, role):
        t.goto("http://127.0.0.1:5173/#/Sign-in")
        t.fill("[name=email]", role + "@medlife.test")
        t.fill("[name=password]", os.environ["DEMO_PASSWORD"])
        t.locator(".authCard .btn").click()
        t.locator(".metric").first.wait_for()

    login(t, "patient")
    t.goto("http://127.0.0.1:5173/#/Contact")
    t.fill("textarea", "Can I check in early?")
    t.get_by_text("Send question").click()
    t.get_by_text("Question sent").wait_for()
    m = new()
    login(m, "manager")
    m.locator("aside").get_by_text("Support").click()
    m.locator("textarea").first.fill("Check in at reception.")
    m.get_by_text("Send reply").first.click()
    m.get_by_text("Branch reply").first.wait_for()
    t.goto("http://127.0.0.1:5173/#/Support")
    t.get_by_text("Check in at reception.").first.wait_for()
    t.locator("aside").get_by_text("Bills").click()
    t.get_by_text("View statement").first.click()
    t.locator(".printDoc").wait_for()
    t.keyboard.press("Escape")
    print("Support and statements pass", flush=True)
