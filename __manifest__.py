# -*- coding: utf-8 -*-
{
    "name": "PLM Auto BOM - Production Plan to BoM & Shortage Purchase Request",
    "summary": "生产计划自动生成物料清单(BOM)，联动仓库库存；缺料自动汇总生成采购申请清单",
    "description": """
PLM Auto BOM
============
1. 自建生产计划单，录入成品、计划数量与物料明细行；
2. 确认计划单时，按明细汇总自动生成标准制造 BOM(mrp.bom)，并下推生成标准制造订单(MO)；
3. 按仓库在手可用量核对每行物料需求，计算缺料量；
4. 缺料物料自动汇总生成采购申请清单，采购部门确认后可下推采购订单(RFQ)。

链路：生产计划 -> 自动 BOM -> 制造订单 -> 库存核对 -> 缺料采购申请 -> (确认) 采购订单
""",
    "version": "20.0.1.1.1",
    "category": "Manufacturing/PLM",
    "author": "Custom",
    "website": "",
    "license": "LGPL-3",
    "depends": [
        "base",
        "mail",
        "stock",
        "mrp",
        "purchase",
        "purchase_stock",
    ],
    "data": [
        "security/plm_auto_bom_groups.xml",
        "security/ir.access.csv",
        "data/sequence.xml",
        "views/production_plan_views.xml",
        "views/purchase_request_views.xml",
        "views/menus.xml",
    ],
    "installable": True,
    "application": True,
}
