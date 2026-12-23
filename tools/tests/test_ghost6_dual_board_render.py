"""Focused canonical renderer checks; browser smoke optionally via Playwright."""
import hashlib
import json
import re
import unittest
from tools.ghost6_dual_board_render import COMPONENTS, payload_bytes, render

def fixture():
    def team(t, rb):
        row = {"player_id": "00-000000"+("1" if t=="AAA" else "2"), "pos":"RB", "full_name":rb, "carries_pg":10,"yards_pg":50,"yards_per_carry":5,"carry_share":.5}
        return {"roster":{"logo":"data:image/webp;base64,UklGRg==","depth_chart":{"starters":[]}}, "offense":{"roles":{"rushers":[row]}}, "defense":{}, "players":{}}
    return {"game_id":"2026_16_AAA_BBB","week":16,"season":2026,"away":"AAA","home":"BBB","kickoff_utc":"2026-12-25T01:15:00Z","teams":{"AAA":team("AAA","Test Runner"),"BBB":team("BBB","Other Runner")},"missing_data":["<script>alert(1)</script>"]}

class RenderTests(unittest.TestCase):
    def test_two_distinct_deterministic_components(self):
        p=fixture()
        for k,v in COMPONENTS.items():
            a=render(p,k)
            self.assertEqual(a,render(p,k))
            self.assertIn('content="'+v+'"',a)
            self.assertIn(hashlib.sha256(payload_bytes(p)).hexdigest(),a)
            self.assertIn('2026_16_AAA_BBB',a)
            self.assertNotIn('<script>alert(1)</script>',a)
            raw=re.search(r'<script type="application/json" id="ghost6-payload">(.*?)</script>',a,re.S).group(1)
            self.assertEqual(json.loads(raw),p)
    def test_unknown_renderer_rejected(self):
        with self.assertRaises(ValueError):
            render(fixture(),"invalid")
    def test_javascript_controls_without_browser(self):
        import shutil
        import subprocess
        if not shutil.which("node"):
            self.skipTest("Node unavailable")
        source = r"""
const vm=require('node:vm');
const fs=require('node:fs');
const doc=fs.readFileSync(0,'utf8');
const scripts=[...doc.matchAll(/<script(?:[^>]+)?>([\s\S]*?)<\/script>/g)].map(x=>x[1]);
const events={};
const root={dataset:{kind:process.argv[1]},innerHTML:'',addEventListener:(k,v)=>events[k]=v};
const context={document:{querySelector:(sel)=>sel==='#ghost6-payload'?{textContent:scripts[0]}:root}};
vm.createContext(context); vm.runInContext(scripts[1],context);
const assert=require('node:assert/strict');
assert.ok(root.innerHTML.includes('GHOST6'));
if(process.argv[1]==='tactical')assert.ok(root.innerHTML.includes('data:image/webp;base64,UklGRg=='));
const tabs=process.argv[1]==='tactical'?['Field','Zones','QB','Routes','Packages']:['Team usage','DEF weakness','Combined'];
for(const tab of tabs){events.click({target:{closest:()=>({dataset:{tab}})}});assert.ok(root.innerHTML.includes('id="active-panel"'));assert.ok(root.innerHTML.includes('data-tab="'+tab+'"'))}
events.click({target:{closest:()=>({dataset:{team:'BBB'}})}});
assert.ok(root.innerHTML.includes('aria-selected="true" data-team="BBB"'));
if(process.argv[1]==='rushing'){events.change({target:{id:'rb-select',value:'00-0000002'}});assert.ok(root.innerHTML.includes('Other Runner'))}
"""
        for kind in COMPONENTS:
            result=subprocess.run(["node","-e",source,kind],input=render(fixture(),kind),text=True,capture_output=True)
            self.assertEqual(result.returncode,0,result.stderr)

    def test_interactive_smoke(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("Playwright unavailable")
        with sync_playwright() as pw:
            try:
                browser=pw.chromium.launch(executable_path="/usr/bin/chromium",args=["--no-sandbox"])
            except Exception as e:
                self.skipTest("Chromium unavailable: "+str(e))
            for width in (375,390,430):
                for kind,tabs in [("tactical",["Field","Zones","QB","Routes","Packages"]),("rushing",["Team usage","DEF weakness","Combined"])]:
                    page=browser.new_page(viewport={"width":width,"height":844})
                    errors=[]
                    page.on("pageerror",lambda e:errors.append(str(e)))
                    page.set_content(render(fixture(),kind))
                    for tab in tabs:
                        page.get_by_role("tab",name=tab,exact=True).click()
                        self.assertEqual(page.get_by_role("tab",name=tab,exact=True).get_attribute("aria-selected"),"true")
                    page.locator("[data-team]").first.click()
                    self.assertEqual(page.locator("[data-team]").first.get_attribute("aria-selected"),"true")
                    page.get_by_text("Full Intelligence & Evidence",exact=True).click()
                    self.assertTrue(page.locator("details[open]").count())
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"),width)
                    self.assertFalse(errors)
                    page.close()
            browser.close()

if __name__=="__main__":
    unittest.main()

