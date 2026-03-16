#            with sync_playwright() as p:
#                browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
#                page = browser.new_page()
#                page.goto(url, wait_until="networkidle")
#                page.wait_for_timeout(1000)
#                html = page.content()
#                browser.close()