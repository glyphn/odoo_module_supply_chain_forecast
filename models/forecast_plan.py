# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, timedelta
import logging
import math
from collections import defaultdict

_logger = logging.getLogger(__name__)

class ForecastPlan(models.Model):
    """
    Main forecast plan model that stores forecasting results and manages
    the core forecasting logic for supply chain optimization.
    """
    _name = 'forecast.plan'
    _description = 'Forecast Plan'
    _order = 'date desc, product_id'
    _rec_name = 'display_name'

    # Basic Information
    name = fields.Char('Forecast Name', required=True, default=lambda self: _('New'))
    display_name = fields.Char('Display Name', compute='_compute_display_name', store=True)
    date = fields.Date('Forecast Date', required=True, default=fields.Date.today)
    period_type = fields.Selection([
        ('weekly', 'Weekly'),
        ('monthly', 'Monthly'),
        ('quarterly', 'Quarterly')
    ], string='Period Type', required=True, default='monthly')
    
    # Product and Location
    product_id = fields.Many2one('product.product', string='Product', required=True)
    location_id = fields.Many2one('stock.location', string='Location', required=True)
    warehouse_id = fields.Many2one('stock.warehouse', string='Warehouse', related='location_id.warehouse_id', store=True)
    
    # Forecasting Details
    forecast_method_id = fields.Many2one('forecast.method', string='Forecast Method', required=True)
    forecast_parameter_id = fields.Many2one('forecast.parameter', string='Forecast Parameters')
    
    # Quantities and Values
    forecasted_quantity = fields.Float('Forecasted Quantity', digits=(16, 2))
    actual_quantity = fields.Float('Actual Quantity', digits=(16, 2))
    forecast_accuracy = fields.Float('Forecast Accuracy (%)', digits=(5, 2))
    forecast_error = fields.Float('Forecast Error', digits=(16, 2))
    
    # Confidence and Risk
    confidence_level = fields.Float('Confidence Level (%)', digits=(5, 2), default=95.0)
    risk_level = fields.Selection([
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High')
    ], string='Risk Level', compute='_compute_risk_level', store=True)
    
    # Status and Workflow
    state = fields.Selection([
        ('draft', 'Draft'),
        ('generated', 'Generated'),
        ('validated', 'Validated'),
        ('approved', 'Approved'),
        ('cancelled', 'Cancelled')
    ], string='Status', default='draft', tracking=True)
    
    # User and Approval
    user_id = fields.Many2one('res.users', string='Created By', default=lambda self: self.env.user)
    approved_by = fields.Many2one('res.users', string='Approved By')
    approved_date = fields.Datetime('Approved Date')
    
    # Notes and Comments
    notes = fields.Text('Notes')
    comments = fields.Text('Comments')
    
    # Computed Fields
    forecast_horizon = fields.Integer('Forecast Horizon (Periods)', compute='_compute_forecast_horizon', store=True)
    last_updated = fields.Datetime('Last Updated', default=fields.Datetime.now)
    
    # Related Records
    replenishment_proposal_ids = fields.One2many('replenishment.proposal', 'forecast_plan_id', string='Replenishment Proposals')
    accuracy_record_ids = fields.One2many('forecast.accuracy', 'forecast_plan_id', string='Accuracy Records')
    
    @api.depends('product_id', 'date', 'period_type')
    def _compute_display_name(self):
        """Compute the display name for the forecast plan"""
        for record in self:
            if record.product_id and record.date:
                record.display_name = f"{record.product_id.name} - {record.date} ({record.period_type})"
            else:
                record.display_name = record.name or _('New Forecast')
    
    @api.depends('confidence_level', 'forecast_accuracy')
    def _compute_risk_level(self):
        """Compute risk level based on confidence and accuracy"""
        for record in self:
            if record.confidence_level >= 90 and record.forecast_accuracy >= 85:
                record.risk_level = 'low'
            elif record.confidence_level >= 75 and record.forecast_accuracy >= 70:
                record.risk_level = 'medium'
            else:
                record.risk_level = 'high'
    
    @api.depends('forecast_parameter_id')
    def _compute_forecast_horizon(self):
        """Compute forecast horizon from parameters"""
        for record in self:
            if record.forecast_parameter_id:
                record.forecast_horizon = record.forecast_parameter_id.forecast_horizon
            else:
                record.forecast_horizon = 12  # Default 12 periods
    
    @api.model
    def create(self, vals):
        """Override create to generate sequence for name"""
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('forecast.plan') or _('New')
        return super(ForecastPlan, self).create(vals)
    
    def action_generate_forecast(self):
        """Generate forecast using the selected method"""
        self.ensure_one()
        
        try:
            # Get historical data
            historical_data = self._get_historical_data()
            
            if not historical_data:
                raise UserError(_('No historical data available for forecasting.'))
            
            # Generate forecast using the selected method
            forecast_result = self.forecast_method_id._generate_forecast(
                historical_data, 
                self.forecast_parameter_id
            )
            
            # Update forecast values
            self.write({
                'forecasted_quantity': forecast_result.get('forecasted_quantity', 0.0),
                'confidence_level': forecast_result.get('confidence_level', 95.0),
                'state': 'generated',
                'last_updated': fields.Datetime.now()
            })
            
            # Create accuracy record
            self._create_accuracy_record(forecast_result)
            
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Forecast Generated'),
                    'message': _('Forecast has been generated successfully.'),
                    'type': 'success',
                }
            }
            
        except Exception as e:
            _logger.error(f"Error generating forecast: {str(e)}")
            raise UserError(_('Error generating forecast: %s') % str(e))
    
    def action_validate_forecast(self):
        """Validate the generated forecast"""
        self.ensure_one()
        
        if self.state != 'generated':
            raise UserError(_('Only generated forecasts can be validated.'))
        
        self.write({
            'state': 'validated',
            'last_updated': fields.Datetime.now()
        })
        
        return True
    
    def action_approve_forecast(self):
        """Approve the forecast and generate replenishment proposals"""
        self.ensure_one()
        
        if self.state != 'validated':
            raise UserError(_('Only validated forecasts can be approved.'))
        
        # Generate replenishment proposals
        self._generate_replenishment_proposals()
        
        self.write({
            'state': 'approved',
            'approved_by': self.env.user.id,
            'approved_date': fields.Datetime.now(),
            'last_updated': fields.Datetime.now()
        })
        
        return True
    
    def action_cancel_forecast(self):
        """Cancel the forecast"""
        self.ensure_one()
        
        self.write({
            'state': 'cancelled',
            'last_updated': fields.Datetime.now()
        })
        
        return True
    
    def _get_historical_data(self):
        """Get historical sales data for forecasting"""
        self.ensure_one()
        
        # Calculate date range for historical data
        end_date = self.date
        start_date = end_date - timedelta(days=365)  # 1 year of data
        
        # Get sales order lines
        sale_lines = self.env['sale.order.line'].search([
            ('product_id', '=', self.product_id.id),
            ('order_id.date_order', '>=', start_date),
            ('order_id.date_order', '<=', end_date),
            ('order_id.state', 'in', ['sale', 'done'])
        ])
        
        # Aggregate data by period
        historical_data = defaultdict(float)
        
        for line in sale_lines:
            period_key = self._get_period_key(line.order_id.date_order)
            historical_data[period_key] += line.product_uom_qty
        
        return dict(historical_data)
    
    def _get_period_key(self, date):
        """Get period key based on period type"""
        if self.period_type == 'weekly':
            return date.isocalendar()[1]  # Week number
        elif self.period_type == 'monthly':
            return date.month
        elif self.period_type == 'quarterly':
            return (date.month - 1) // 3 + 1
        else:
            return date.month  # Default to monthly
    
    def _create_accuracy_record(self, forecast_result):
        """Create accuracy record for tracking forecast performance"""
        self.ensure_one()
        
        self.env['forecast.accuracy'].create({
            'forecast_plan_id': self.id,
            'forecasted_quantity': forecast_result.get('forecasted_quantity', 0.0),
            'actual_quantity': 0.0,  # Will be updated when actual data is available
            'forecast_date': self.date,
            'accuracy_percentage': 0.0,  # Will be calculated when actual data is available
            'method_used': self.forecast_method_id.name,
            'parameters_used': str(self.forecast_parameter_id.name if self.forecast_parameter_id else 'Default'),
        })
    
    def _generate_replenishment_proposals(self):
        """Generate replenishment proposals based on forecast"""
        self.ensure_one()
        
        # Calculate reorder point
        reorder_point = self._calculate_reorder_point()
        
        # Calculate suggested quantity
        current_stock = self._get_current_stock()
        suggested_quantity = max(0, reorder_point - current_stock)
        
        if suggested_quantity > 0:
            # Create replenishment proposal
            self.env['replenishment.proposal'].create({
                'forecast_plan_id': self.id,
                'product_id': self.product_id.id,
                'location_id': self.location_id.id,
                'suggested_quantity': suggested_quantity,
                'reorder_point': reorder_point,
                'current_stock': current_stock,
                'proposal_type': 'purchase',  # Default to purchase
                'priority': 'medium',
                'state': 'draft'
            })
    
    def _calculate_reorder_point(self):
        """Calculate reorder point based on lead time and safety stock"""
        self.ensure_one()
        
        # Get lead time (in days)
        lead_time = self.forecast_parameter_id.lead_time_days if self.forecast_parameter_id else 30
        
        # Calculate lead time demand
        daily_demand = self.forecasted_quantity / 30  # Assuming monthly forecast
        lead_time_demand = daily_demand * lead_time
        
        # Calculate safety stock
        safety_stock = self.forecast_parameter_id.safety_stock_percentage if self.forecast_parameter_id else 0.2
        safety_stock_quantity = self.forecasted_quantity * safety_stock
        
        return lead_time_demand + safety_stock_quantity
    
    def _get_current_stock(self):
        """Get current stock level for the product and location"""
        self.ensure_one()
        
        stock_quant = self.env['stock.quant'].search([
            ('product_id', '=', self.product_id.id),
            ('location_id', '=', self.location_id.id)
        ], limit=1)
        
        return stock_quant.quantity if stock_quant else 0.0
    
    @api.model
    def _create_demo_forecasts(self):
        """Create demo forecasts for testing"""
        # This method will be called during module installation
        # to create sample data for demonstration purposes
        pass
    
    def name_get(self):
        """Custom name display for forecast plans"""
        result = []
        for record in self:
            name = f"{record.product_id.name} - {record.date}"
            result.append((record.id, name))
        return result
