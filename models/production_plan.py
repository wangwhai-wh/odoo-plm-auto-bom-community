# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.fields import Command


class PlmProductionPlan(models.Model):
    _name = 'plm.production.plan'
    _description = 'Production Plan (Auto BoM)'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char('Reference', default='New', copy=False, readonly=True, index='btree')
    product_id = fields.Many2one(
        'product.product', 'Finished Product', required=True, tracking=True,
        domain="[('type', '=', 'consu')]", check_company=True)
    product_qty = fields.Float(
        'Plan Quantity', default=1.0, required=True, digits='Product Unit', tracking=True)
    uom_id = fields.Many2one('uom.uom', 'Unit', required=True)
    date_planned = fields.Datetime('Plan Date', default=fields.Datetime.now, tracking=True)
    warehouse_id = fields.Many2one(
        'stock.warehouse', 'Warehouse',
        default=lambda self: self.env['stock.warehouse'].search([], limit=1),
        check_company=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('done', 'Done'),
        ('cancel', 'Cancelled'),
    ], default='draft', tracking=True, index=True)
    bom_id = fields.Many2one('mrp.bom', 'Generated BoM', readonly=True, copy=False)
    production_id = fields.Many2one('mrp.production', 'Manufacturing Order', readonly=True, copy=False)
    line_ids = fields.One2many('plm.production.plan.line', 'plan_id', 'Components', copy=True)
    request_ids = fields.One2many('auto.purchase.request', 'plan_id', 'Purchase Requests', readonly=True)
    request_count = fields.Integer(compute='_compute_request_count')
    note = fields.Html('Notes')
    company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env.company)

    @api.depends('request_ids')
    def _compute_request_count(self):
        for rec in self:
            rec.request_count = len(rec.request_ids)

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.uom_id = self.product_id.uom_id

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name') or vals['name'] == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('plm.production.plan') or '/'
        return super().create(vals_list)

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def action_confirm(self):
        for rec in self:
            if rec.state != 'draft':
                raise UserError(_('Only a draft plan can be confirmed (current state: %s).', rec.state))
            if not rec.line_ids:
                raise UserError(_('Please add at least one component line on the plan.'))
            if rec.product_qty <= 0:
                raise UserError(_('Plan quantity must be positive.'))
            rec._build_bom()
            rec._create_production()
            rec._check_shortage()
            rec.state = 'confirmed'
            rec.message_post(body=_('Plan confirmed: BoM and manufacturing order generated, stock shortage checked.'))

    def action_draft(self):
        self.write({'state': 'draft'})

    def action_done(self):
        self.write({'state': 'done'})

    def action_cancel(self):
        self.write({'state': 'cancel'})

    def recompute_shortage(self):
        """重新核对在手库存并补充缺料采购申请（不重建 BoM/MO）。"""
        for rec in self:
            if rec.state != 'confirmed':
                raise UserError(_('Stock can only be rechecked on a confirmed plan.'))
            rec._check_shortage()
            rec.message_post(body=_('Stock rechecked: the shortage purchase request was recomputed.'))
        return True

    # ------------------------------------------------------------------
    # BoM / MO generation
    # ------------------------------------------------------------------
    def _build_bom(self):
        self.ensure_one()
        if self.bom_id:
            return self.bom_id
        bom = self.env['mrp.bom'].create({
            'product_tmpl_id': self.product_id.product_tmpl_id.id,
            'product_id': self.product_id.id,
            'type': 'normal',
            'product_qty': 1.0,
            'uom_id': self.product_id.uom_id.id,
            'company_id': self.company_id.id,
            'bom_line_ids': [Command.create({
                'product_id': line.product_id.id,
                'product_qty': line.product_qty,
                'uom_id': line.uom_id.id,
            }) for line in self.line_ids],
        })
        self.bom_id = bom
        return bom

    def _create_production(self):
        self.ensure_one()
        if self.production_id:
            return self.production_id
        mo = self.env['mrp.production'].create({
            'product_id': self.product_id.id,
            'product_qty': self.product_qty,
            'uom_id': self.uom_id.id,
            'bom_id': self.bom_id.id,
            'date_deadline': self.date_planned,
            'origin': self.name,
            'company_id': self.company_id.id,
        })
        mo.action_confirm()
        self.production_id = mo
        return mo

    # ------------------------------------------------------------------
    # Shortage check & purchase request
    # ------------------------------------------------------------------
    def _get_available_qty(self, product):
        """仓库内部库位的可用量：在手 - 已预留 + 本计划自己的预留。

        本计划下推的制造订单会把子件预留掉。若把这部分也算作“已被占用”，
        库存刚好够料时也会被判成缺料，从而重复采购，所以这里把它加回来。
        """
        self.ensure_one()
        quants = self.env['stock.quant'].sudo().search([
            ('product_id', '=', product.id),
            ('location_id.usage', '=', 'internal'),
            ('company_id', '=', self.company_id.id),
        ])
        available = sum(quants.mapped('quantity')) - sum(quants.mapped('reserved_quantity'))
        if self.production_id:
            own_reserved = self.env['stock.move.line'].sudo().search([
                ('product_id', '=', product.id),
                ('production_id', '=', self.production_id.id),
                ('state', 'not in', ('done', 'cancel')),
            ])
            available += sum(own_reserved.mapped('quantity'))
        return max(available, 0.0)

    def _refresh_available(self):
        for rec in self:
            for line in rec.line_ids:
                line.available_qty = rec._get_available_qty(line.product_id)

    def _check_shortage(self):
        self.ensure_one()
        self._refresh_available()

        # 按子件聚合：先把同一子件的所有行需求累加，再与可用量比一次。
        # 若按单行判定，同一子件拆成多行时每行都拿全量可用量去比，缺料会被漏算。
        agg = {}
        for line in self.line_ids:
            product = line.product_id
            vals = agg.setdefault(product, {
                'demand': 0.0,
                'available': line.available_qty or 0.0,
                'uom': line.uom_id,
            })
            vals['demand'] += line.planned_qty or 0.0

        line_commands = []
        for product, vals in agg.items():
            shortage = max(vals['demand'] - vals['available'], 0.0)
            if shortage <= 0:
                continue
            line_commands.append(Command.create({
                'product_id': product.id,
                'demand_qty': vals['demand'],
                'available_qty': vals['available'],
                'shortage_qty': shortage,
                'uom_id': vals['uom'].id,
            }))

        open_request = self.request_ids.filtered(lambda r: r.state == 'draft')[:1]
        if not line_commands:
            if open_request and open_request.line_ids:
                open_request.write({'line_ids': [Command.clear()]})
                open_request.message_post(body=_(
                    'Stock is sufficient again: the shortage lines of this request were cleared.'))
            return self.env['auto.purchase.request']

        if open_request:
            # 整体重算：先清空旧行再写入，避免重复核对时行数越滚越多
            open_request.write({'line_ids': [Command.clear()] + line_commands})
            open_request.message_post(body=_('Shortage recomputed from plan %s.', self.name))
            return open_request

        request = self.env['auto.purchase.request'].create({
            'plan_id': self.id,
            'company_id': self.company_id.id,
            'line_ids': line_commands,
        })
        request.message_post(body=_('Shortage purchase request generated from production plan %s.', self.name))
        return request

    def action_view_requests(self):
        self.ensure_one()
        action = self.env.ref('plm_auto_bom.auto_purchase_request_action').read()[0]
        action['domain'] = [('plan_id', '=', self.id)]
        return action
