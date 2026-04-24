# -*- coding: utf-8 -*-
# PATRON! test paketi. Odoo test runner bu modülü `--test-enable -i patron`
# çağrısı ile keşfeder. Tüm testler TransactionCase tabanlıdır ve Ollama
# servisine gitmez — LLM bağımlılığı olan kısımlar mock'lanır veya atlanır.

from . import test_tool_registry
from . import test_export_tools
from . import test_alerts
