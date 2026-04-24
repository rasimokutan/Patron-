# -*- coding: utf-8 -*-
# PATRON! tool katmanı — LLM'in çağırabileceği her fonksiyon burada bir
# AbstractModel olarak tanımlanır. base_tool soyut temel, tool_registry
# keşif + dispatch noktası, kalanı her bir tool dosyası.

from . import base_tool
from . import tool_registry
from . import get_sales_summary
from . import get_top_customers
from . import get_purchase_summary
from . import get_stock_levels
from . import get_accounting_summary
from . import get_mrp_summary
from . import get_recent_orders
from . import get_invoices_by_partner
from . import get_sales_by_product
from . import get_low_stock_alert
from . import get_cashflow_summary
from . import get_customer_balance
from . import get_supplier_balance
from . import get_overdue_invoices
from . import get_production_pipeline
from . import export_to_excel
from . import export_to_pdf
