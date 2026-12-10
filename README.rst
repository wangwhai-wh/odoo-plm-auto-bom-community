PLM Auto BoM（生产计划 → 自动 BOM → 缺料采购申请）
=====================================================

模块目标
--------
1. 自建「生产计划单」，录入成品、计划数量与物料明细行；
2. 确认计划单时，按明细汇总自动生成标准制造 BOM（mrp.bom），并下推生成标准制造订单（MO）；
3. 按仓库内部库位在手可用量核对每行物料需求，计算缺料量；
4. 缺料物料自动汇总生成「采购申请清单」，采购部门确认、选定供应商后可下推采购订单（RFQ）。

业务链路
--------
生产计划 → 自动生成 BOM → 制造订单 → 库存核对 → 缺料采购申请 →（确认 + 选供应商）→ 采购订单

数据模型
--------
- ``plm.production.plan``          生产计划单
- ``plm.production.plan.line``    计划单物料明细行（需求/可用/缺料）
- ``auto.purchase.request``       采购申请清单
- ``auto.purchase.request.line``  申请清单行（待采购量）

主要动作
--------
- ``action_confirm``        校验 → 生成 BOM → 下推 MO → 核料生成采购申请 → 置 Confirmed
- ``recompute_shortage``    重新核对在手库存并补充缺料申请（不重建 BOM/MO）
- ``action_confirm``(申请)  采购确认申请单
- ``action_create_purchase_order``  确认后按缺料行生成采购订单（RFQ）

依赖
----
base, mail, stock, mrp, purchase, purchase_stock

注意事项
--------
- 成品与子件产品类型需为 ``consu``（可制造/可库存）；子件若要走采购，需勾选 ``Can be Purchased``。
- 缺料判断口径：内部库位在手量（quantity - reserved_quantity），未纳入在途与安全库存。
- 采购订单单价默认取产品成本价（standard_price），可在 RFQ 上再调整。
- 安装本模块会随依赖自动安装官方 mrp / purchase / purchase_stock 底座模块。
