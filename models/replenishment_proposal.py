# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
import logging
from datetime import datetime, timedelta

_logger = logging.getLogger(__name__)

class ReplenishmentProposal(models.Model):
    """
    Replenishment proposal model that manages procurement suggestions
    and inventory replenishment workflows based on forecasts.
    """
    _name = 'replenishment.proposal'
    _description = 'Replenishment Proposal'
    _order = 'priority desc, create_date desc'
    _rec_name = 'display_name'

    # Basic Information
    name = fields.Char('Proposal Name', required=True, default=lambda self: _('New'))
    display_name = fields.Char('Display Name', compute='_compute_display_name', store=True)
    description = fields.Text('Description')
    
    # Product and Location
    product_id = fields.Many2one('product.product', string='Product', required=True)
    location_id = fields.Many2one('stock.location', string='Location', required=True)
    warehouse_id = fields.Many2one('stock.warehouse', string='Warehouse', related='location_id.warehouse_id', store=True)
    
    # Quantities
    suggested_quantity = fields.Float('Suggested Quantity', digits=(16, 2), required=True)
    approved_quantity = fields.Float('Approved Quantity', digits=(16, 2))
    current_stock = fields.Float('Current Stock', digits=(16, 2))
    reorder_point = fields.Float('Reorder Point', digits=(16, 2))
    safety_stock = fields.Float('Safety Stock', digits=(16, 2))
    
    # Proposal Details
    proposal_type = fields.Selection([
        ('purchase', 'Purchase Order'),
        ('manufacture', 'Manufacturing Order'),
        ('transfer', 'Transfer Order'),
        ('adjustment', 'Stock Adjustment')
    ], string='Proposal Type', required=True, default='purchase')
    
    priority = fields.Selection([
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('urgent', 'Urgent')
    ], string='Priority', default='medium')
    
    urgency_level = fields.Selection([
        ('normal', 'Normal'),
        ('soon', 'Soon'),
        ('asap', 'ASAP'),
        ('critical', 'Critical')
    ], string='Urgency Level', default='normal', compute='_compute_urgency_level', store=True)
    
    # Dates and Timing
    proposed_date = fields.Date('Proposed Date', default=fields.Date.today)
    required_date = fields.Date('Required Date')
    lead_time_days = fields.Integer('Lead Time (Days)', default=30)
    expected_delivery_date = fields.Date('Expected Delivery Date', compute='_compute_expected_delivery', store=True)
    
    # Supplier Information
    supplier_id = fields.Many2one('res.partner', string='Supplier', domain=[('supplier_rank', '>', 0)])
    supplier_lead_time = fields.Integer('Supplier Lead Time (Days)', default=30)
    supplier_price = fields.Float('Supplier Price', digits=(16, 2))
    currency_id = fields.Many2one('res.currency', string='Currency', default=lambda self: self.env.company.currency_id)
    
    # Cost Analysis
    total_cost = fields.Float('Total Cost', digits=(16, 2), compute='_compute_total_cost', store=True)
    unit_cost = fields.Float('Unit Cost', digits=(16, 2))
    setup_cost = fields.Float('Setup Cost', digits=(16, 2), default=0.0)
    holding_cost = fields.Float('Holding Cost', digits=(16, 2), compute='_compute_holding_cost', store=True)
    
    # Status and Workflow
    state = fields.Selection([
        ('draft', 'Draft'),
        ('pending', 'Pending Review'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('ordered', 'Ordered'),
        ('received', 'Received'),
        ('cancelled', 'Cancelled')
    ], string='Status', default='draft', tracking=True)
    
    # User and Approval
    user_id = fields.Many2one('res.users', string='Created By', default=lambda self: self.env.user)
    approved_by = fields.Many2one('res.users', string='Approved By')
    approved_date = fields.Datetime('Approved Date')
    rejected_by = fields.Many2one('res.users', string='Rejected By')
    rejected_date = fields.Datetime('Rejected Date')
    rejection_reason = fields.Text('Rejection Reason')
    
    # Related Records
    forecast_plan_id = fields.Many2one('forecast.plan', string='Related Forecast')
    purchase_order_id = fields.Many2one('purchase.order', string='Purchase Order')
    manufacturing_order_id = fields.Many2one('mrp.production', string='Manufacturing Order')
    transfer_order_id = fields.Many2one('stock.picking', string='Transfer Order')
    
    # Notes and Comments
    notes = fields.Text('Notes')
    comments = fields.Text('Comments')
    
    # Computed Fields
    stockout_risk = fields.Float('Stockout Risk (%)', digits=(5, 2), compute='_compute_stockout_risk', store=True)
    days_until_stockout = fields.Integer('Days Until Stockout', compute='_compute_days_until_stockout', store=True)
    last_updated = fields.Datetime('Last Updated', default=fields.Datetime.now)
    
    @api.depends('product_id', 'proposal_type', 'suggested_quantity')
    def _compute_display_name(self):
        """Compute the display name for the replenishment proposal"""
        for record in self:
            if record.product_id:
                record.display_name = f"{record.product_id.name} - {record.proposal_type.title()} ({record.suggested_quantity})"
            else:
                record.display_name = record.name or _('New Proposal')
    
    @api.depends('priority', 'days_until_stockout', 'stockout_risk')
    def _compute_urgency_level(self):
        """Compute urgency level based on priority and stockout risk"""
        for record in self:
            if record.priority == 'urgent' or record.stockout_risk > 80:
                record.urgency_level = 'critical'
            elif record.priority == 'high' or record.days_until_stockout < 7:
                record.urgency_level = 'asap'
            elif record.priority == 'medium' or record.days_until_stockout < 14:
                record.urgency_level = 'soon'
            else:
                record.urgency_level = 'normal'
    
    @api.depends('proposed_date', 'lead_time_days')
    def _compute_expected_delivery(self):
        """Compute expected delivery date based on lead time"""
        for record in self:
            if record.proposed_date and record.lead_time_days:
                record.expected_delivery_date = record.proposed_date + timedelta(days=record.lead_time_days)
            else:
                record.expected_delivery_date = False
    
    @api.depends('suggested_quantity', 'unit_cost', 'setup_cost')
    def _compute_total_cost(self):
        """Compute total cost of the proposal"""
        for record in self:
            quantity = record.approved_quantity or record.suggested_quantity
            record.total_cost = (quantity * record.unit_cost) + record.setup_cost
    
    @api.depends('suggested_quantity', 'unit_cost')
    def _compute_holding_cost(self):
        """Compute holding cost for the proposal"""
        for record in self:
            quantity = record.approved_quantity or record.suggested_quantity
            # Assume 20% annual holding cost
            annual_holding_rate = 0.20
            record.holding_cost = (quantity * record.unit_cost * annual_holding_rate) / 365 * record.lead_time_days
    
    @api.depends('current_stock', 'reorder_point')
    def _compute_stockout_risk(self):
        """Compute stockout risk percentage"""
        for record in self:
            if record.reorder_point > 0:
                if record.current_stock <= 0:
                    record.stockout_risk = 100.0
                elif record.current_stock < record.reorder_point:
                    risk_percentage = ((record.reorder_point - record.current_stock) / record.reorder_point) * 100
                    record.stockout_risk = min(100.0, risk_percentage)
                else:
                    record.stockout_risk = 0.0
            else:
                record.stockout_risk = 0.0
    
    @api.depends('current_stock', 'forecast_plan_id')
    def _compute_days_until_stockout(self):
        """Compute days until stockout based on current stock and forecasted demand"""
        for record in self:
            if record.forecast_plan_id and record.forecast_plan_id.forecasted_quantity > 0:
                daily_demand = record.forecast_plan_id.forecasted_quantity / 30  # Assuming monthly forecast
                if daily_demand > 0:
                    record.days_until_stockout = int(record.current_stock / daily_demand)
                else:
                    record.days_until_stockout = 999  # No demand
            else:
                record.days_until_stockout = 999  # No forecast available
    
    @api.model
    def create(self, vals):
        """Override create to generate sequence for name"""
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('replenishment.proposal') or _('New')
        return super(ReplenishmentProposal, self).create(vals)
    
    def action_submit_for_review(self):
        """Submit proposal for review"""
        self.ensure_one()
        
        if self.state != 'draft':
            raise UserError(_('Only draft proposals can be submitted for review.'))
        
        self.write({
            'state': 'pending',
            'last_updated': fields.Datetime.now()
        })
        
        # Send notification to approvers
        self._send_review_notification()
        
        return True
    
    def action_approve_proposal(self):
        """Approve the replenishment proposal"""
        self.ensure_one()
        
        if self.state != 'pending':
            raise UserError(_('Only pending proposals can be approved.'))
        
        if not self.approved_quantity:
            self.approved_quantity = self.suggested_quantity
        
        self.write({
            'state': 'approved',
            'approved_by': self.env.user.id,
            'approved_date': fields.Datetime.now(),
            'last_updated': fields.Datetime.now()
        })
        
        # Create the actual order based on proposal type
        self._create_order()
        
        return True
    
    def action_reject_proposal(self):
        """Reject the replenishment proposal"""
        self.ensure_one()
        
        if self.state != 'pending':
            raise UserError(_('Only pending proposals can be rejected.'))
        
        return {
            'name': _('Reject Proposal'),
            'type': 'ir.actions.act_window',
            'res_model': 'replenishment.proposal.reject.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_proposal_id': self.id}
        }
    
    def action_create_order(self):
        """Create the actual order from approved proposal"""
        self.ensure_one()
        
        if self.state != 'approved':
            raise UserError(_('Only approved proposals can create orders.'))
        
        self._create_order()
        
        return True
    
    def _create_order(self):
        """Create the actual order based on proposal type"""
        self.ensure_one()
        
        try:
            if self.proposal_type == 'purchase':
                self._create_purchase_order()
            elif self.proposal_type == 'manufacture':
                self._create_manufacturing_order()
            elif self.proposal_type == 'transfer':
                self._create_transfer_order()
            elif self.proposal_type == 'adjustment':
                self._create_stock_adjustment()
            
            self.write({
                'state': 'ordered',
                'last_updated': fields.Datetime.now()
            })
            
        except Exception as e:
            _logger.error(f"Error creating order for proposal {self.name}: {str(e)}")
            raise UserError(_('Error creating order: %s') % str(e))
    
    def _create_purchase_order(self):
        """Create purchase order from proposal"""
        self.ensure_one()
        
        if not self.supplier_id:
            raise UserError(_('Supplier is required for purchase proposals.'))
        
        # Create purchase order
        purchase_order = self.env['purchase.order'].create({
            'partner_id': self.supplier_id.id,
            'date_order': self.proposed_date,
            'date_planned': self.expected_delivery_date,
            'location_id': self.location_id.id,
        })
        
        # Create purchase order line
        self.env['purchase.order.line'].create({
            'order_id': purchase_order.id,
            'product_id': self.product_id.id,
            'name': self.product_id.name,
            'product_qty': self.approved_quantity,
            'product_uom': self.product_id.uom_po_id.id,
            'price_unit': self.supplier_price or self.product_id.standard_price,
            'date_planned': self.expected_delivery_date,
        })
        
        self.purchase_order_id = purchase_order.id
    
    def _create_manufacturing_order(self):
        """Create manufacturing order from proposal"""
        self.ensure_one()
        
        # Create manufacturing order
        manufacturing_order = self.env['mrp.production'].create({
            'product_id': self.product_id.id,
            'product_qty': self.approved_quantity,
            'product_uom_id': self.product_id.uom_id.id,
            'location_src_id': self.location_id.id,
            'location_dest_id': self.location_id.id,
            'date_planned_start': self.proposed_date,
            'date_planned_finished': self.expected_delivery_date,
        })
        
        self.manufacturing_order_id = manufacturing_order.id
    
    def _create_transfer_order(self):
        """Create transfer order from proposal"""
        self.ensure_one()
        
        # Find source location (another warehouse)
        source_location = self.env['stock.location'].search([
            ('warehouse_id', '!=', self.warehouse_id.id),
            ('usage', '=', 'internal')
        ], limit=1)
        
        if not source_location:
            raise UserError(_('No source location found for transfer.'))
        
        # Create transfer order
        transfer_order = self.env['stock.picking'].create({
            'picking_type_id': self.env['stock.picking.type'].search([
                ('code', '=', 'internal'),
                ('warehouse_id', '=', self.warehouse_id.id)
            ], limit=1).id,
            'location_id': source_location.id,
            'location_dest_id': self.location_id.id,
            'scheduled_date': self.expected_delivery_date,
        })
        
        # Create move line
        self.env['stock.move'].create({
            'picking_id': transfer_order.id,
            'product_id': self.product_id.id,
            'name': self.product_id.name,
            'product_uom_qty': self.approved_quantity,
            'product_uom': self.product_id.uom_id.id,
            'location_id': source_location.id,
            'location_dest_id': self.location_id.id,
        })
        
        self.transfer_order_id = transfer_order.id
    
    def _create_stock_adjustment(self):
        """Create stock adjustment from proposal"""
        self.ensure_one()
        
        # Create inventory adjustment
        inventory_adjustment = self.env['stock.quant'].create({
            'product_id': self.product_id.id,
            'location_id': self.location_id.id,
            'quantity': self.approved_quantity,
        })
    
    def _send_review_notification(self):
        """Send notification to approvers"""
        self.ensure_one()
        
        # Get users with approval rights
        approvers = self.env['res.users'].search([
            ('groups_id', 'in', self.env.ref('supply_chain_forecast.group_forecast_manager').id)
        ])
        
        for approver in approvers:
            self.env['mail.message'].create({
                'model': 'replenishment.proposal',
                'res_id': self.id,
                'message_type': 'notification',
                'subtype_id': self.env.ref('mail.mt_comment').id,
                'body': f'New replenishment proposal {self.name} requires your review.',
                'partner_ids': [(4, approver.partner_id.id)],
            })
    
    def action_view_related_order(self):
        """View the related order"""
        self.ensure_one()
        
        if self.purchase_order_id:
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'purchase.order',
                'res_id': self.purchase_order_id.id,
                'view_mode': 'form',
                'target': 'current',
            }
        elif self.manufacturing_order_id:
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'mrp.production',
                'res_id': self.manufacturing_order_id.id,
                'view_mode': 'form',
                'target': 'current',
            }
        elif self.transfer_order_id:
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'stock.picking',
                'res_id': self.transfer_order_id.id,
                'view_mode': 'form',
                'target': 'current',
            }
        
        return False
    
    def name_get(self):
        """Custom name display for replenishment proposals"""
        result = []
        for record in self:
            name = f"{record.product_id.name} - {record.proposal_type.title()}"
            result.append((record.id, name))
        return result
