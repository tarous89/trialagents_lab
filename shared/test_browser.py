"""Offline buyer UI regression test. Run with Playwright after shared/build.py."""
import gzip
import json
import os
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright


def exercise(page, runtime):
    with gzip.open(runtime / "catalogue.json.gz") as source:
        products = json.load(source)
    forms = json.loads((runtime / "buyer-forms.json").read_text())
    countries = json.loads((runtime / "countries.json").read_text())
    menu = [{k: p[k] for k in ("label", "category_id", "product_id")} for p in products]
    errors = []
    reviews = []
    followups = []
    reply_text = "See amended terms"
    actions = []
    sample = json.loads(Path(os.environ["LAB_TEST_SAMPLE"]).read_text()) if os.environ.get("LAB_TEST_SAMPLE") else None
    workspace = {}
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.set_default_timeout(4000)

    def serve(route):
        if route.request.url == "https://lab.test/":
            return route.fulfill(content_type="text/html", body=(runtime / "index.html").read_bytes())
        if route.request.url != "https://lab.test/lab-api":
            return route.abort()
        data = route.request.post_data_json
        actions.append(data["action"])
        if data["action"] == "menu":
            return route.fulfill(json={"workspace":workspace or None,"account":{"name":"Buyer","email":"a@example.test","used":0},"menu": menu, "groups": {p["category_id"]: 10 for p in menu}})
        if data["action"] == "saveProjects":
            if data["base"] != workspace["version"] and data["version"] != workspace["version"]:
                return route.fulfill(json={"conflict":True})
            workspace.update(version=data["version"], snapshot=data["snapshot"])
            return route.fulfill(json={"version":data["version"]})
        if data["action"] == "directory":
            return route.fulfill(json={"vendors":[{"vendor_id":"outside","name":"Example Company","domain":"vendor.example"}]})
        if data["action"] == "preview":
            return route.fulfill(json={"canReview":True})
        if data["action"] == "review":
            assert len(data["targets"])>0
            reviews.append(data)
            return route.fulfill(json={"preview":{"product":"Laboratory gloves","quantity":2},"reviewId":"test","available":True})
        if data["action"] == "approve":
            return route.fulfill(json={"id":"quote"})
        if data["action"]=="followup":
            followups.append(data)
            return route.fulfill(json={"state":"queued","text":data["message"]})
        if data["action"] == "quoteEvents":
            marker=sample["dashboard"]["rows"][0]["revision"] if workspace.get("listings") else ("1" if reply_text=="See amended terms" else "2")
            return route.fulfill(content_type="text/event-stream",body=f": heartbeat\n\ndata: {marker}\n\n")
        if data["action"] == "dashboard":
            if sample and workspace.get("listings"):
                return route.fulfill(json=sample["dashboard"])
            def response(choice,**extra):
                return {"at":"2026-01-02","response":{"choice":choice,**extra}}
            offer=response("yes",shipping=True,destination="UK",f={"answers":["Two boxes"],"price":"10","delivery":"3","valid":"2099-12-31","lead":"2"})
            vendors=[
                {"id":"a","company":"Example Company","state":"Not sent · No email available"},
                {"id":"b","company":"Revised","state":"Declined","answers":[response("no",reason="Unavailable",f={}),offer]},
                {"id":"c","company":"Updated","canFollow":True,"domain":"vendor.test",
                 "outgoing":[{"kind":"vendor","at":"2026-01-01","state":"sent","text":"Original request text"}],"state":"Email received","answers":[response("email",needsReview=True,text=reply_text),offer]},
                {"id":"d","company":"Waiting","state":"Delivered","receipt":"test"}]
            return route.fulfill(json={"used":0,"mailReady":True,"rows":[{"id":"quote","revision":"1" if reply_text=="See amended terms" else "2","created":"2026-01-01","spec":{"code":"LAB-TEST","title":"Gloves","buyer":"Buyer","region":"UK","rows":[["Quantity","2"]]},"vendors":vendors}]})
        if data["action"] == "vendors":
            start = data["offset"]
            return route.fulfill(json={"rows":[{"vendor_id":str(i),"display_name":f"Vendor {i}", "domain":"vendor.test", "evidence":[]}
                                              for i in range(start,start+65)],"more":65 if not start else None})
        assert data["action"] == "form"
        return route.fulfill(json={**forms[data["pid"]], "countries": countries})

    page.route("**/*", serve)
    def archived():
        assert not page.locator("#quotes-rail").get_by_text("Quotes",exact=True).count()
        page.get_by_role("button",name="Settings",exact=True).click()
        page.get_by_text("Personal & preferences",exact=True).click()
        page.get_by_text("Sign out",exact=True).wait_for()
        assert page.get_by_text("Quote preferences for this visit").count()
        page.get_by_role("button",name="Archived quotes",exact=True).click()
    for width, height in [(1440,820), (1024,768), (390,780), (360,640)]:
        page.set_viewport_size({"width":width, "height":height})
        page.goto("https://lab.test/")
        if sample:
            workspace.update(sample["owner"])
            page.reload()
            page.get_by_role("button", name="Example quote", exact=False).first.click()
            assert "β-actin" in page.locator("[data-field=target]").input_value()
            assert page.locator(".title-inp").input_value()=="Example quote"
            page.locator(".step").nth(1).click()
            assert page.locator("#vendors tbody tr").count()==5
            assert page.locator("#vendors tbody input:checked").count()==3
            assert "EUR 100" in page.locator("#vendors").inner_text()
            page.locator("#clear").click()
            page.locator("#add-vendor").click()
            page.locator("dialog [name=company]").fill("Example Company")
            page.locator("#suggestions button").first.click()
            page.locator("dialog .btn-primary").click()
            page.evaluate("app.flush()")
            page.reload()
            page.locator("#vendors tbody tr").filter(has_text="Example Company").wait_for()
            assert page.locator("#vendors tbody tr").count()==6
            assert page.locator("#vendors tbody input:checked").count()==1
            page.locator("#review").click()
            assert "Example Company" in page.locator(".recipient").inner_text()
            assert page.locator("#approve").is_disabled()
            assert "Fictional example · Read only" not in page.locator("body").inner_text()
            assert not page.get_by_role("button",name="Cancel",exact=True).count()
            assert "View the three replies" not in page.locator("#vendors").inner_text()
            assert "100 µg" in page.locator("#request-copy").inner_text()
            page.keyboard.press("Escape")
            assert "@" not in page.locator("#vendors").inner_text()
            page.locator(".view-quotes").click()
            sheet=page.locator("main #comparison")
            sheet.get_by_text("3 replied",exact=True).wait_for()
            assert not page.locator("dialog[open]").count()
            assert "€110.00" in sheet.inner_text()
            assert sheet.locator(".rf-line label").count()==3
            assert page.evaluate("document.body.scrollWidth")<=width
            sheet.get_by_label("Sort vendors").select_option(label="Lowest total")
            assert "East" in sheet.locator(".rf-line label").first.inner_text()
            sheet.get_by_label("Shortlist East").check()
            sheet.get_by_label("Shortlist Central").check()
            sheet.get_by_text("Compare (2)",exact=True).click()
            assert "€112.00" in sheet.locator(".rf-matrix").inner_text()
            sheet.get_by_text("View details",exact=True).first.click()
            assert "same lot" in sheet.locator(".rf-thread").inner_text()
            assert page.evaluate("document.body.scrollWidth")<=width
            page.evaluate("app.flush()")
            page.reload()
            sheet.get_by_text("Compare (2)",exact=True).wait_for()
            page.locator(".archive-quote").click()
            popup=page.get_by_role("dialog",name="Archive quote?")
            assert "Settings → Archived quotes" in popup.inner_text()
            popup.get_by_text("Cancel").click()
            sheet.get_by_text("3 replied",exact=True).wait_for()
            page.locator(".archive-quote").click()
            popup.get_by_text("Archive quote",exact=True).click()
            page.evaluate("app.flush()")
            page.reload()
            page.locator(".pcard").first.wait_for()
            assert not page.locator("nav button").filter(has_text="Example quote").count()
            archived()
            row=page.locator(".archive-row").first
            assert row.locator("button").bounding_box()["x"] > row.locator("strong").bounding_box()["x"]
            page.get_by_role("button",name="Restore quote").click()
            page.evaluate("app.flush()")
            page.reload()
            sheet.get_by_text("3 replied",exact=True).wait_for()
            assert page.locator(".title-inp").input_value()=="Example quote"
            assert not set(actions).intersection({"review","approve","vendors","prices"})
            workspace.clear()
            page.reload()
        page.locator(".pcard").last.click()
        assert page.locator(".pcard").count() == 0
        assert page.locator(".category-chip").count() == 9
        assert page.locator("[data-field]").count() == 0
        assert page.locator("#products button").first.bounding_box()["y"] < height - 50
        assert page.evaluate("document.body.scrollWidth") <= width
        page.locator("[data-category=antibodies]").click()
        assert page.locator("[data-product=primary_antibody]").is_visible()
        page.locator("[data-category=antibodies]").click()
        assert page.locator(".pcard").count() == 9

    def field(key):
        return page.locator(f"[data-field={key}]")

    page.set_viewport_size({"width":1360,"height":900})
    for category, name in (("proteins", "Proteins"), ("peptides", "Peptides")):
        card = page.locator(f"[data-category={category}]")
        assert card.inner_text().startswith(name)
        card.click()
        assert card.inner_text() == name
        assert page.locator("#products button").count() == 2
        card.click()
    page.get_by_role("button",name="Archive quote",exact=True).click()
    page.locator("dialog[open] .btn-primary").click()
    assert page.evaluate("app.state.reqs.length")==2
    archived()
    page.get_by_role("button",name="Restore quote").click()
    assert page.evaluate("app.state.sel")=="first"
    page.reload()
    page.locator(".pcard").first.wait_for()
    checked = 0
    for pid, form in forms.items():
        assert set(form) == {"manualReview", "variants"}
        page.evaluate("async id=>app.choose(app.state.reqs[0],app.menu.find(p=>p.product_id===id))", pid)
        types = form["variants"]
        assert field("quantity").is_visible() and field("country").is_visible(), pid
        if len(types)>1:
            assert field("subtype").input_value() == next(iter(types))
        for kind, defs in types.items():
            if len(types)>1:
                field("subtype").select_option(kind)
            assert not page.get_by_role('searchbox').count(), (pid,kind)
            assert page.locator("[data-field]:required").count() >= 2
            assert field("comment").count() == 1
            assert page.locator("main [data-field]").last.get_attribute("data-field") == "comment"
            assert not page.locator("#extras [data-field]:required").count()
            assert page.locator("#finalize").is_disabled()
            optional = page.locator("#extras [data-field]")
            if optional.count():
                summary = page.locator("#extras summary")
                assert not optional.first.is_visible()
                assert str(optional.count()) in summary.inner_text()
                summary.click()
                assert optional.last.is_visible()
            assert page.locator("select[multiple]").count() == 0
            assert "template" not in page.locator("main").inner_text().lower()
            for f in defs:
                assert f["placeholder"] and f["placeholder"] != f["label"]
                assert not {"ai_instruction","description","instructions","scope"} & f.keys()
            # Exercise conditional branches without submitting any buyer inputs.
            reachable = page.evaluate("""() => {
              const r=app.state.reqs[0], original=app.state.values[r.id]
              const keys=new Set()
              const collect=()=>document.querySelectorAll('[data-field]').forEach(n=>keys.add(n.dataset.field))
              collect()
              for(const values of [
                {unit:'pack',variant:'named_clone',control_option:'present',donor_basis:'pooled'},
                {referenceMode:'exact_catalog',lot_rule:'specific_lot',matching:'matched_supplier_lot',set_type:'buyer_list'},
                {referenceMode:'rrid',pricing_basis:'previous_quote',minimum_viability_pct:'1',measurement_basis:'other_documented'}
              ]){
                app.state.values[r.id]={...original,...values}
                app.draw()
                collect()
              }
              app.state.values[r.id]=original
              app.draw()
              return [...keys]
            }""")
            missing = {f["key"] for f in defs} - set(reachable)
            assert not missing, (pid,kind,missing)
            checked += 1
    assert (len(forms), checked) == (46,53)
    page.goto("https://lab.test/")
    page.locator("[data-category=antibodies]").click()
    page.locator("[data-product=primary_antibody]").click()
    page.locator("#products").wait_for(state="detached")
    field("quantity").fill("3")
    field("unit").select_option("vial")
    page.locator("#extras summary").click()
    field("host").fill("Example")
    field("subtype").select_option("exact")
    assert field("quantity").input_value() == "3" and not field("host").count()
    assert field("product_name").is_visible()
    field("referenceMode").select_option("exact_catalog")
    field("catalog_id").fill("REF01")
    field("referenceMode").select_option("name")
    assert not field("catalog_id").count()
    field("referenceMode").select_option("exact_catalog")
    assert field("catalog_id").input_value() == "REF01"
    field("subtype").select_option("primary")
    assert field("host").input_value() == "Example" and not field("catalog_id").count()
    page.locator("[data-category=antibodies]").click()
    page.locator("[data-product=secondary_antibody]").click()
    page.locator("#products").wait_for(state="detached")
    assert field("quantity").input_value() == ""
    page.locator("[data-category=antibodies]").click()
    page.locator("[data-product=primary_antibody]").click()
    page.locator("#products").wait_for(state="detached")
    assert field("host").input_value() == "Example"
    for width in (1360,390):
        page.set_viewport_size({"width":width,"height":800})
        page.goto("https://lab.test/")
        page.locator("[data-category=cells]").click()
        product = page.locator("[data-product=cell_line]")
        product.click()
        page.locator("#extras summary").click()
        for key in ("intended_use", "documents"):
            button = field(key)
            assert button.get_attribute("aria-expanded") == "false"
            button.click()
            boxes = page.locator(f"#options-{key} input")
            boxes.first.check()
            boxes.nth(1).check()
            selected = button.inner_text()
            assert ", " in selected and "_" not in selected
            boxes.nth(1).press("Escape")
            assert not boxes.first.is_visible()
            assert button.evaluate("el=>el===document.activeElement")
            button.press("ArrowDown")
            assert boxes.first.is_checked() and boxes.nth(1).is_checked()
            boxes.nth(1).uncheck()
            assert button.inner_text() != selected
            page.locator("#extras summary").click()
            page.locator("#extras summary").click()
            assert not boxes.first.is_visible()
            field("country").select_option("GB")
            button.click()
            assert boxes.first.is_checked() and not boxes.nth(1).is_checked()
            assert page.evaluate("document.body.scrollWidth") <= width
            boxes.first.uncheck()
            boxes.first.press("Escape")
            assert button.inner_text() == "Choose one or more options"
        page.locator("[data-category=cells]").click()
        assert product.get_attribute("aria-pressed") == "true"
        assert product.evaluate("el=>getComputedStyle(el).borderWidth") == "0px"
    workspace.update(key="buyer-test",version="",snapshot=None)
    page.goto("https://lab.test/")
    page.locator(".title-inp").fill("First project")
    page.locator(".rail-new").click()
    page.locator(".title-inp").fill("Second project")
    page.locator("[data-category=consumables]").click()
    page.locator("[data-product=lab_glove]").click()
    field("size").fill("M")
    page.reload()
    assert field("size").input_value()=="M"
    assert page.locator(".title-inp").input_value()=="Second project"
    assert page.evaluate("app.state.reqs[1].title")=="First project"
    page.evaluate("window.original = document.querySelector('[data-field=size]')")
    field("country").select_option("GB")
    field("quantity").fill("2")
    field("unit").select_option("item")
    assert page.evaluate("original===document.querySelector('[data-field=size]')")
    page.evaluate("app.state.prefs.name='Example Buyer'")
    page.locator("#finalize").click()
    review = page.locator("#review")
    review.wait_for()
    assert review.is_disabled()
    unknown = page.locator("tbody td:nth-child(4) .unknown-value").first
    assert unknown.inner_text() == "Unknown" and not page.locator(".price-wait").count()
    unknown.scroll_into_view_if_needed()
    page.evaluate("new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))")
    unknown.focus()
    tip = page.locator("#unknown-help")
    assert tip.is_visible() and "assistant" in tip.inner_text() and "request quotes" in tip.inner_text()
    page.keyboard.press("Escape")
    assert not tip.is_visible()
    page.evaluate("window.firstRow = document.querySelector('tbody tr')")
    page.locator("tbody input").first.check()
    page.locator("#bulk").click()
    assert page.locator("tbody input:checked").count()==130
    assert page.evaluate("firstRow===document.querySelector('tbody tr')")
    page.evaluate("document.querySelector('main').scrollTop=1600")
    assert 550<=review.bounding_box()["y"]<800
    review.click()
    page.locator(".recipient").first.wait_for()
    assert page.locator(".recipient").count()==3
    page.locator("#more").click()
    assert len(page.locator("#vendor-tip").inner_text().splitlines())==130
    page.keyboard.press("Escape")
    assert not page.locator("#vendor-tip").is_visible()
    switch = page.locator("#anonymous")
    assert "Example Buyer" not in page.locator("#request-copy").inner_text()
    switch.click()
    assert "Example Buyer" in page.locator("#request-copy").inner_text()
    switch.click()
    assert "Example Buyer" not in page.locator("#request-copy").inner_text()
    assert page.locator("#approve").is_enabled()
    assert "eligible" not in page.locator("body").inner_text().lower()
    assert "excluded" not in page.locator("body").inner_text().lower()
    page.keyboard.press("Escape")
    page.locator("#clear").click()
    assert page.locator("#clear").is_disabled()
    assert review.is_disabled() and not page.locator("tbody input:checked").count()
    for i in range(2):
        page.locator("#add-vendor").click()
        page.locator("[name=company]").fill("Example")
        page.locator("#suggestions button").first.click()
        page.locator("dialog .btn-primary").click()
        assert page.locator("tbody tr").count()==131
        assert page.locator("tbody tr").first.locator("td:nth-child(5) .unknown-value").inner_text() == "Unknown"
        assert page.locator("tbody input:checked").count()==1
    page.wait_for_function("!app.dirty && !app.inflight")
    page.evaluate("sessionStorage.clear()")
    page.reload()
    review.wait_for()
    assert page.locator("tbody tr").count()==131
    assert page.locator("tbody input:checked").count()==1
    review.click()
    page.locator("#approve").click()
    page.get_by_text("Not sent · No email available",exact=False).wait_for()
    page.reload()
    page.get_by_text("Not sent · No email available",exact=False).wait_for()
    assert page.evaluate("app.state.reqs[0].approved")=="quote"
    assert not page.locator("dialog[open]").count()
    sheet=page.locator("main #comparison")
    assert sheet.locator(".rf-line label").count()==4
    assert sheet.locator(".rf-stats strong").nth(1).inner_text()=="0"
    sheet.get_by_label("Find a vendor").fill("Updated")
    sheet.get_by_text("View details",exact=True).click()
    assert "Two boxes" in sheet.locator(".rf-scroll").inner_text()
    assert "See amended terms" in sheet.locator(".rf-thread").inner_text()
    assert "Verify the sender" in sheet.locator(".rf-thread").inner_text()
    assert "Original request text" in sheet.locator(".rf-thread").inner_text()
    assert sheet.locator(".rf-site").first.get_attribute("href")=="https://vendor.test"
    sheet.get_by_text("Follow up",exact=True).click()
    sheet.locator("textarea").fill("Please confirm the total.")
    reads=actions.count("dashboard")
    page.wait_for_timeout(1350)
    assert actions.count("dashboard")==reads
    reply_text="Revised delivery terms"
    sheet.get_by_text(reply_text,exact=False).first.wait_for(timeout=16000)
    assert sheet.get_by_label("Find a vendor").input_value()=="Updated"
    assert sheet.locator("textarea").input_value()=="Please confirm the total."
    assert sheet.locator("textarea:focus").count()==1
    page.once("dialog",lambda d:d.dismiss())
    sheet.get_by_text("Send follow-up",exact=True).click()
    assert not followups
    page.once("dialog",lambda d:d.accept())
    sheet.get_by_text("Send follow-up",exact=True).click()
    sheet.get_by_text("Follow-up queued.",exact=False).wait_for()
    assert followups[0]["target"]=="c" and followups[0]["requestId"]=="quote" and "email" not in followups[0]
    sheet.get_by_label("Find a vendor").fill("Revised")
    assert "Declined" in sheet.locator(".rf-line").last.inner_text()
    assert "€13.00" not in sheet.locator(".rf-line").last.inner_text()
    assert not sheet.get_by_text("All quotes",exact=True).count()
    assert not sheet.get_by_text("Refresh",exact=True).count()
    assert sheet.locator(".rf-head").get_by_text("Select up to four vendors",exact=False).count()==1
    page.locator(".step").nth(1).click()
    assert page.locator(".view-quotes").is_enabled()
    assert review.inner_text()=="Send again"
    page.locator("#clear").click()
    assert review.is_disabled() and page.locator(".view-quotes").is_enabled()
    assert page.locator("#vendors .rf-site").count()>0
    page.locator("#add-vendor").click()
    page.locator("[name=company]").fill("Example")
    page.locator("#suggestions button").first.click()
    page.locator("dialog [name=email]").fill("sales@vendor.example")
    page.locator("dialog .btn-primary").click()
    page.reload()
    review.click()
    page.locator("#approve").wait_for()
    assert page.locator("#approve").is_enabled()
    assert reviews[-1]["requestId"] == reviews[-2]["requestId"]
    assert reviews[-1]["targets"][0]["email"] == "sales@vendor.example"
    assert not errors, errors
    print("PASS 46 products, 53 variants, all buyer fields, compact picker and draft switching")


def vendor_answers(page, runtime):
    sent, errors = [], []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.set_default_timeout(4000)
    def serve(route):
        if not route.request.url.startswith("https://lab.test/vendor"):
            return route.abort()
        if route.request.method=="GET":
            return route.fulfill(content_type="text/html", body=(runtime/"vendor.html").read_bytes())
        data=route.request.post_data_json
        if data["action"]=="load":
            return route.fulfill(json={"messages":[{"created":"2026-01-01","message":"Please confirm."}],"company":"Example","email":"sales@example.test","spec":{
                "rows":[["Quantity","2"],["Item","Gloves"],["Comment","Availability?"]],
                "title":"Test","region":"Germany","code":"TEST","buyer":"Buyer"}})
        sent.append(data)
        return route.fulfill(json={"ok":True})
    page.route("**/*", serve)
    page.goto("https://lab.test/vendor#abc")
    page.get_by_placeholder("Reply to the buyer").fill("Received")
    page.get_by_text("Send reply",exact=True).click()
    page.get_by_text("Reply sent.",exact=True).wait_for()
    assert sent.pop()["action"]=="message"
    page.get_by_label("Answer for Comment").fill("Unavailable this month")
    page.get_by_label("Answer for Quantity").fill("Minimum 10")
    page.get_by_text("No, decline",exact=True).click()
    page.get_by_text("Minimum order too high",exact=True).click()
    page.get_by_label("Your name",exact=True).fill("Example Sales")
    page.locator("button.btn-primary").click()
    page.wait_for_function("app.state.submitted")
    assert sent[0]["answers"]==["Minimum 10","","Unavailable this month"]
    assert not errors,errors
    print("PASS optional vendor answers retain the original RFQ field order")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        try:
            vendor_answers(browser.new_page(), Path(sys.argv[1]) / "lab-runtime")
            exercise(browser.new_page(reduced_motion="no-preference"), Path(sys.argv[1]) / "lab-runtime")
        finally:
            browser.close()
