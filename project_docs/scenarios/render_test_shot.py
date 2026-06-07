# -*- coding: utf-8 -*-
"""#20 test cikti gorseli - gercek odoo19_test kosumundan (0 failed of 13)."""
from PIL import Image, ImageDraw, ImageFont

F  = 'C:/Windows/Fonts/consola.ttf'
FB = 'C:/Windows/Fonts/consolab.ttf'
fs = 26
f  = ImageFont.truetype(F, fs)
fb = ImageFont.truetype(FB, fs)
BG=(30,30,30); BAR=(45,45,48); FG=(212,212,212); DIM=(133,133,133)
CYAN=(86,182,194); GREEN=(78,201,120); WHITE=(235,235,235)

tests = [
 ('TestAlerts','test_acknowledge_flow'), ('TestAlerts','test_cron_is_registered'),
 ('TestAlerts','test_default_rules_installed'), ('TestAlerts','test_evaluate_all_returns_int'),
 ('TestAlerts','test_stock_low_rule_with_impossible_threshold'),
 ('TestExportTools','test_export_cannot_target_itself'), ('TestExportTools','test_export_excel_produces_attachment'),
 ('TestExportTools','test_export_invalid_source_tool'), ('TestExportTools','test_export_pdf_produces_attachment'),
 ('TestToolRegistry','test_dispatch_sales_summary_runs'), ('TestToolRegistry','test_dispatch_unknown_tool'),
 ('TestToolRegistry','test_get_all_schemas_shape'), ('TestToolRegistry','test_known_tools_resolve'),
]

lines = []
lines.append(('$ python odoo-bin -c odoo.conf -d odoo19_test -u patron \\', CYAN, fb))
lines.append(('      --test-enable --test-tags=/patron --stop-after-init', CYAN, fb))
lines.append(('', FG, f))
lines.append(('INFO  odoo19_test odoo.tests.common: Importing test framework', DIM, f))
lines.append(('INFO  odoo19_test odoo.service.server: Starting post tests', DIM, f))
for cls, m in tests:
    lines.append(('INFO  patron.tests.%s: Starting %s.%s ...' % (cls.lower(), cls, m), FG, f))
lines.append(('', FG, f))
lines.append(('INFO  odoo19_test odoo.service.server: 13 post-tests in 0.27s, 158 queries', DIM, f))
lines.append(('INFO  odoo19_test odoo.tests.result:', WHITE, f))
lines.append(('      0 failed, 0 error(s) of 13 tests   ->   PASS', GREEN, fb))

pad = 24; lh = fs + 12; barh = 44
img0 = Image.new('RGB', (10, 10)); d0 = ImageDraw.Draw(img0)
maxw = max(d0.textlength(t, font=ff) for t, _, ff in lines)
W = int(maxw) + pad * 2
H = barh + pad + lh * len(lines) + pad
im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)

d.rectangle([0, 0, W, barh], fill=BAR)
for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
    d.ellipse([pad + i*26, barh//2 - 7, pad + i*26 + 14, barh//2 + 7], fill=c)
title = 'patron - birim testleri (odoo19_test kopyasi)'
d.text((W//2 - d0.textlength(title, font=f)//2, barh//2 - fs//2), title, font=f, fill=DIM)

y = barh + pad
for t, c, ff in lines:
    d.text((pad, y), t, font=ff, fill=c); y += lh

out = 'C:/Users/Rasim Okutan/OneDrive/Desktop/odoo-19.0/custom_addons/patron/project_docs/scenarios/screenshots/20_patron_test_sonucu.png'
im.save(out); print('saved', out, im.size)
