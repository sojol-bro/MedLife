"""Exercise the built UI with deterministic fictional API responses and no database writes."""
import os
from playwright.sync_api import expect, sync_playwright

base = "http://127.0.0.1:5173/"
branch = {"id": 1, "name": "Dhaka", "address": "Center"}
doctor = {"id": 1, "name": "Dr Test", "specialty": "Cardiology", "portrait": 0}
booked = {"id": 9, "day": "2030-02-02", "doctor": 1, "branch": 1,
          "start": "2030-02-02T03:00:00Z", "state": "Booked"}
slots = [dict(id=i, doctor=1, branch=1, fee=500, start=f"2030-02-0{i}T04:00:00Z") for i in (2, 3)]
visit = dict(booked, patient="Demo", doctor=doctor["name"], doctor_id=1, code=7,
             branch="Dhaka", version=1, reports=[], paid=0, fee=500, serial=None)
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
    page = browser.new_page(timezone_id="America/New_York")
    page.set_default_timeout(6000)
    role = "patient"
    active = True

    def respond(route):
        global active
        path = route.request.url.split("/api/")[1]
        if path.startswith("home/"):
            bookings = [booked] if active and (role == "patient" or "patient=7" in path) else []
            data = dict(csrf="test", branches=[branch], doctors=[doctor], slots=slots,
                        bookings=bookings, user=dict(name="Demo", role=role, branch=1))
        elif path.startswith("patients/"):
            data = [dict(id=7, name="Demo", dob="1990-01-01")]
        elif path == "desk/":
            data = dict(visits=[dict(visit, state="Booked" if active else "Cancelled")], sessions=[], notices=[], audit=[])
        elif path == "change/":
            payload = route.request.post_data_json
            if payload["action"] == "Cancel":
                active = False
            else:
                assert payload["action"] in ("Book", "Reschedule")
                slot = next(s for s in slots if s["id"] == payload["slot"])
                booked.update(day=slot["start"][:10], start=slot["start"])
                visit.update(start=slot["start"])
                active = True
            data = {"ok": True}
        else:
            raise AssertionError(path)
        route.fulfill(json=data)

    page.route("**/api/**", respond)
    for path in ["Home", "Doctors", "Doctor/1", "Departments/Cardiology", "Branch/1", "Booking", "Overview", "Appointments"]:
        print("Checking", path, flush=True)
        page.goto(base + "#/" + path)
        badge = page.locator(".bookingStatus").first
        expect(badge.locator(".bookedBadge")).to_have_text("Booked")
        expect(badge).to_contain_text("Dhaka")
        badge.get_by_role("button", name="View Appointment").click()
        expect(badge).to_contain_text("Appointment #9")
        expect(page.get_by_role("button", name="Book this time")).to_have_count(0)
        if path == "Doctor/1":
            expect(page.locator(".chips button")).to_have_count(0)
            expect(page.locator("#directory-date option", has_text="Booked")).to_have_count(1)
            badge.get_by_text("Choose Another Date").click()
            expect(page.locator(".chips button")).to_have_count(1)

    page.get_by_role("button", name="Book appointment", exact=True).click()
    modal = page.locator("dialog")
    expect(modal.locator(".bookedBadge")).to_be_visible()
    expect(modal.get_by_text("Confirm appointment")).to_have_count(0)
    expect(modal.locator(".times button")).to_have_count(0)
    modal.get_by_text("Choose Another Date").click()
    expect(modal.locator(".times button")).to_have_count(1)
    modal.get_by_label("Close").click()
    page.get_by_role("button", name="Reschedule", exact=True).click()
    expect(modal.locator(".times button")).to_have_count(1)
    modal.get_by_label("Close").click()

    page.get_by_role("button", name="Cancel", exact=True).click()
    page.get_by_role("button", name="Confirm cancel").click()
    expect(page.locator(".bookedBadge")).to_have_count(0)
    page.goto(base + "#/Booking")
    expect(page.get_by_role("button", name="Book this time")).to_be_visible()

    page.get_by_role("button", name="Book this time").click()
    modal.get_by_text("Confirm appointment").click()
    modal.get_by_text("My appointments").click()
    expect(page.locator(".bookingStatus").first).to_contain_text("Feb")
    page.get_by_role("button", name="Reschedule", exact=True).click()
    modal.get_by_label("Visit date").select_option("2030-02-03")
    modal.locator(".times button").first.click()
    modal.get_by_text("Confirm appointment").click()
    modal.get_by_text("My appointments").click()
    expect(page.locator(".bookingStatus").first).to_contain_text("3 Feb")
    assert booked["day"] == "2030-02-03"

    booked.update(day="2030-02-02", start="2030-02-02T03:00:00Z")
    role, active = "reception", True
    page.goto(base + "?workflow=reception#/Patients")
    page.get_by_placeholder("Exact phone number").fill("01000000011")
    page.get_by_role("button", name="Search", exact=True).click()
    page.get_by_text("Book visit").click()
    expect(modal.locator(".bookedBadge")).to_be_visible()
    expect(modal.locator(".times button")).to_have_count(0)
    expect(modal.get_by_text("Confirm appointment")).to_have_count(0)
    modal.get_by_text("Choose Another Date").click()
    expect(modal.locator(".times button")).to_have_count(1)
    browser.close()
    print("Booking controls passed on all eight routes, the booking and reschedule dialogs, and reception lookup.")
