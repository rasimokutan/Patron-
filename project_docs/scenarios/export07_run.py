# -*- coding: utf-8 -*-
"""Standalone: export_to_excel tool'unu calistir, xlsx'i diske yaz, rollback (kalici ek yok)."""
import base64, sys
sys.path.insert(0, r'C:\Users\Rasim Okutan\OneDrive\Desktop\odoo-19.0')
import odoo
from odoo.tools import config

config.parse_config(['-c', r'C:\Users\Rasim Okutan\OneDrive\Desktop\odoo-19.0\odoo.conf',
                     '-d', 'odoo19_v1', '--no-http'])
OUT = r'C:\Users\Rasim Okutan\OneDrive\Desktop\odoo-19.0\custom_addons\patron\project_docs\scenarios\export07.xlsx'

registry = odoo.modules.registry.Registry('odoo19_v1')
with registry.cursor() as cr:
    env = odoo.api.Environment(cr, odoo.SUPERUSER_ID, {})
    # patron grubundaki gercek kullaniciyi kullan (access check icin)
    user = env['res.users'].search([('login', '=', 'rasim@tez.com')], limit=1)
    if user:
        env = odoo.api.Environment(cr, user.id, {})
    reg = env['patron.tool.registry']
    tries = [
        ('get_top_customers', {'period': 'year', 'limit': 5}),
        ('get_top_customers', {'limit': 5}),
        ('get_top_customers', {}),
        ('get_sales_summary', {'period': 'year'}),
    ]
    done = False
    for st, args in tries:
        try:
            r = reg.dispatch('export_to_excel',
                             {'source_tool': st, 'source_args': args,
                              'title': 'En Cok Satis Yapan 5 Musteri'})
        except Exception as e:
            print('EXPORT_EXC', st, repr(e)); continue
        d = r.get('data') if isinstance(r, dict) and isinstance(r.get('data'), dict) else r
        if r.get('status') == 'success' and d and d.get('attachment_id'):
            att = env['ir.attachment'].browse(d['attachment_id'])
            with open(OUT, 'wb') as f:
                f.write(base64.b64decode(att.datas))
            print('EXPORT_OK', st, 'rows=', d.get('row_count'),
                  'file=', d.get('filename'), 'size=', d.get('size_bytes'))
            done = True
            break
        else:
            err = (d or {}).get('error') if isinstance(d, dict) else r.get('error')
            print('EXPORT_TRY_FAIL', st, 'status=', r.get('status'), 'err=', err)
    if not done:
        print('EXPORT_ALL_FAILED')
    cr.rollback()
print('DONE')
