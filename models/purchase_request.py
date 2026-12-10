# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.fields import Command


class AutoPurchaseRequest(models.Model):
    _name = 'auto.purchase.request'
    _description = 'Purchase Request (Material Shortage)'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char('Reference', default='New', copy=False, readonly=True, index='btree')
    plan_id = fields.Many2one('plm.production.plan', 'Source Plan', readonly=True, check_company=True)
    partner_id = fields.Many2one(
        'res.partner', 'Vendor',
        domain="[('supplier_rank', '>', 0)]", help='Vendor used when generating the purchase order.')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('ordered', 'Ordered'),
        ('cancel', 'Cancelled'),
    ], default='draft', tracking=True, index=True)
    line_ids = fields.One2many('auto.purchase.request.line', 'request_id', 'Request Lines', copy=True)
    user_id = fields.Many2one('res.users', 'Buyer', default=lambda self: self.env.user)
    company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env.company)
    note = fields.Html('Notes')
    order_count = fields.Integer(compute='_compute_order_count')

    @api.depends('line_ids.order_line_id')
    def _compute_order_count(self):
        for req in self:
            req.order_count = len(req.line_ids.order_line_id)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name') or vals['name'] == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('auto.purchase.request') or '/'
        return super().create(vals_list)

    def action_confirm(self):
        self.write({'state': 'confirmed'})
        for req in self:
            req.message_post(body=_('Purchase request confirmed by %s.', self.env.user.name))

    def action_cancel(self):
        self.write({'state': 'cancel'})

    def action_create_purchase_order(self):
        """采购确认后下推生成采购订单(RFQ)。"""
        orders = self.env['purchase.order']
        for req in self:
            if not req.partner_id:
                raise UserError(_('Please select a vendor on request %s before generating the purchase order.', req.name))
            if not req.line_ids:
                raise UserError(_('Request %s has no lines.', req.name))

            order = self.env['purchase.order'].create({
                'partner_id': req.partner_id.id,
                'company_id': req.company_id.id,
                'origin': req.name,
                'order_line': [Command.create({
                    'product_id': line.product_id.id,
                    'product_qty': line.shortage_qty,
                    'uom_id': line.uom_id.id,
                    'date_planned': fields.Datetime.now(),
                    'price_unit': line.product_id.standard_price or 0.0,
                }) for line in req.line_ids],
            })

            # 按产品回写生成的 PO 行
            po_lines_by_product = {line.product_id.id: line for line in order.order_line}
            for line in req.line_ids:
                line.order_line_id = po_lines_by_product.get(line.product_id.id)

            req.state = 'ordered'
            req.message_post(body=_('Purchase order %s generated.', order.name))
            orders |= order

        action = self.env.ref('purchase.purchase_rfq').read()[0]
        if len(orders) == 1:
            action['views'] = [(False, 'form')]
            action['res_id'] = orders.id
        else:
            action['domain'] = [('id', 'in', orders.ids)]
        return action
