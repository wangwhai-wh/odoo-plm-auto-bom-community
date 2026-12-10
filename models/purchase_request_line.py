# -*- coding: utf-8 -*-
from odoo import fields, models


class AutoPurchaseRequestLine(models.Model):
    _name = 'auto.purchase.request.line'
    _description = 'Purchase Request Line (Shortage)'
    _order = 'sequence, id'

    request_id = fields.Many2one(
        'auto.purchase.request', 'Request', required=True,
        index=True, ondelete='cascade')
    sequence = fields.Integer(default=10)
    product_id = fields.Many2one(
        'product.product', 'Product', required=True,
        domain="[('purchase_ok', '=', True)]", check_company=True)
    demand_qty = fields.Float('Required Qty', digits='Product Unit')
    available_qty = fields.Float('Available On Hand', digits='Product Unit')
    shortage_qty = fields.Float('To Purchase Qty', digits='Product Unit')
    uom_id = fields.Many2one('uom.uom', 'Unit', required=True)
    order_line_id = fields.Many2one(
        'purchase.order.line', 'Generated PO Line', readonly=True, copy=False)
    company_id = fields.Many2one(
        'res.company', related='request_id.company_id', store=True, readonly=True)
