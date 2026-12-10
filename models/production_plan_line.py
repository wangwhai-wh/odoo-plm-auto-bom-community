# -*- coding: utf-8 -*-
from odoo import api, fields, models


class PlmProductionPlanLine(models.Model):
    _name = 'plm.production.plan.line'
    _description = 'Production Plan Component Line'
    _order = 'sequence, id'

    plan_id = fields.Many2one(
        'plm.production.plan', 'Production Plan',
        required=True, index=True, ondelete='cascade')
    sequence = fields.Integer(default=10)
    product_id = fields.Many2one(
        'product.product', 'Component', required=True,
        domain="[('type', 'in', ['consu', 'service'])]", check_company=True)
    product_qty = fields.Float(
        'Qty per Unit', default=1.0, required=True, digits='Product Unit')
    uom_id = fields.Many2one(
        'uom.uom', 'Unit', required=True,
        default=lambda self: self.env['uom.uom'].search([], limit=1))
    planned_qty = fields.Float(
        'Required Qty', compute='_compute_planned_qty', store=True,
        digits='Product Unit')
    available_qty = fields.Float(
        'Available On Hand', digits='Product Unit',
        help='当前仓库内部库位的在手可用量（已扣除预留）')
    shortage_qty = fields.Float(
        'Shortage Qty', compute='_compute_shortage', store=True,
        digits='Product Unit')
    company_id = fields.Many2one(
        'res.company', related='plan_id.company_id', store=True, readonly=True)

    @api.depends('product_qty', 'plan_id.product_qty')
    def _compute_planned_qty(self):
        for line in self:
            line.planned_qty = (line.product_qty or 0.0) * (line.plan_id.product_qty or 0.0)

    @api.depends('planned_qty', 'available_qty', 'plan_id.line_ids.planned_qty')
    def _compute_shortage(self):
        """按“子件”而不是按“行”算缺料：同一子件拆成多行时，需求要先累加。"""
        for plan in self.plan_id:
            totals = {}
            for line in plan.line_ids:
                totals[line.product_id] = totals.get(line.product_id, 0.0) + (line.planned_qty or 0.0)
            for line in plan.line_ids:
                demand = totals.get(line.product_id, 0.0)
                line.shortage_qty = max(demand - (line.available_qty or 0.0), 0.0)
        for line in self.filtered(lambda l: not l.plan_id):
            line.shortage_qty = max((line.planned_qty or 0.0) - (line.available_qty or 0.0), 0.0)

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id and self.product_id.uom_id:
            self.uom_id = self.product_id.uom_id
