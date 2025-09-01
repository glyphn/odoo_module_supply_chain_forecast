# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
import logging

_logger = logging.getLogger(__name__)

class ForecastGenerationWizard(models.TransientModel):
    """
    Wizard for generating forecasts for multiple products
    """
    _name = 'forecast.generation.wizard'
    _description = 'Forecast Generation Wizard'

    # Selection Criteria
    product_ids = fields.Many2many('product.product', string='Products', 
                                 domain=[('forecast_enabled', '=', True), ('type', '=', 'product')])
    product_category_ids = fields.Many2many('product.category', string='Product Categories')
    location_ids = fields.Many2many('stock.location', string='Locations', 
                                  domain=[('usage', '=', 'internal')])
    
    # Forecasting Parameters
    forecast_method_id = fields.Many2one('forecast.method', string='Forecast Method', required=True)
    forecast_parameter_id = fields.Many2one('forecast.parameter', string='Forecast Parameters')
    period_type = fields.Selection([
        ('weekly', 'Weekly'),
        ('monthly', 'Monthly'),
        ('quarterly', 'Quarterly')
    ], string='Period Type', required=True, default='monthly')
    
    # Date Range
    start_date = fields.Date('Start Date', required=True, default=fields.Date.today)
    end_date = fields.Date('End Date', required=True)
    forecast_horizon = fields.Integer('Forecast Horizon (Periods)', default=12)
    
    # Options
    overwrite_existing = fields.Boolean('Overwrite Existing Forecasts', default=False)
    generate_replenishment = fields.Boolean('Generate Replenishment Proposals', default=True)
    send_notifications = fields.Boolean('Send Notifications', default=True)
    
    # Results
    forecast_count = fields.Integer('Forecasts Generated', readonly=True)
    error_count = fields.Integer('Errors', readonly=True)
    error_messages = fields.Text('Error Messages', readonly=True)
    
    @api.onchange('product_category_ids')
    def _onchange_product_categories(self):
        """Update product selection when categories change"""
        if self.product_category_ids:
            products = self.env['product.product'].search([
                ('categ_id', 'in', self.product_category_ids.ids),
                ('forecast_enabled', '=', True),
                ('type', '=', 'product')
            ])
            self.product_ids = products
    
    @api.onchange('start_date')
    def _onchange_start_date(self):
        """Set default end date based on start date and horizon"""
        if self.start_date and self.forecast_horizon:
            from datetime import datetime, timedelta
            start = datetime.strptime(self.start_date, '%Y-%m-%d')
            
            if self.period_type == 'weekly':
                end = start + timedelta(weeks=self.forecast_horizon)
            elif self.period_type == 'monthly':
                end = start + timedelta(days=self.forecast_horizon * 30)
            else:  # quarterly
                end = start + timedelta(days=self.forecast_horizon * 90)
            
            self.end_date = end.date()
    
    @api.constrains('start_date', 'end_date')
    def _check_date_range(self):
        """Validate date range"""
        for record in self:
            if record.start_date and record.end_date:
                if record.start_date >= record.end_date:
                    raise ValidationError(_('End date must be after start date.'))
    
    def action_generate_forecasts(self):
        """Generate forecasts for selected products"""
        self.ensure_one()
        
        # Validate inputs
        if not self.product_ids and not self.product_category_ids:
            raise UserError(_('Please select products or product categories.'))
        
        if not self.location_ids:
            raise UserError(_('Please select at least one location.'))
        
        # Get products to process
        products = self.product_ids
        if self.product_category_ids:
            category_products = self.env['product.product'].search([
                ('categ_id', 'in', self.product_category_ids.ids),
                ('forecast_enabled', '=', True),
                ('type', '=', 'product')
            ])
            products = products | category_products
        
        products = products.filtered(lambda p: p.forecast_enabled)
        
        if not products:
            raise UserError(_('No products with forecasting enabled found.'))
        
        # Initialize counters
        forecast_count = 0
        error_count = 0
        error_messages = []
        
        # Generate forecasts
        for product in products:
            for location in self.location_ids:
                try:
                    # Check for existing forecasts
                    existing_forecast = self.env['forecast.plan'].search([
                        ('product_id', '=', product.id),
                        ('location_id', '=', location.id),
                        ('date', '>=', self.start_date),
                        ('date', '<=', self.end_date)
                    ], limit=1)
                    
                    if existing_forecast and not self.overwrite_existing:
                        continue
                    
                    # Create or update forecast plan
                    forecast_vals = {
                        'product_id': product.id,
                        'location_id': location.id,
                        'forecast_method_id': self.forecast_method_id.id,
                        'forecast_parameter_id': self.forecast_parameter_id.id if self.forecast_parameter_id else False,
                        'period_type': self.period_type,
                        'date': self.start_date,
                    }
                    
                    if existing_forecast and self.overwrite_existing:
                        existing_forecast.write(forecast_vals)
                        forecast_plan = existing_forecast
                    else:
                        forecast_plan = self.env['forecast.plan'].create(forecast_vals)
                    
                    # Generate forecast
                    forecast_plan.action_generate_forecast()
                    
                    # Generate replenishment proposals if requested
                    if self.generate_replenishment and forecast_plan.state == 'generated':
                        forecast_plan.action_approve_forecast()
                    
                    forecast_count += 1
                    
                except Exception as e:
                    error_count += 1
                    error_message = f"Error processing {product.name} at {location.name}: {str(e)}"
                    error_messages.append(error_message)
                    _logger.error(error_message)
        
        # Update wizard with results
        self.write({
            'forecast_count': forecast_count,
            'error_count': error_count,
            'error_messages': '\n'.join(error_messages) if error_messages else ''
        })
        
        # Send notifications if requested
        if self.send_notifications and forecast_count > 0:
            self._send_notifications(forecast_count, error_count)
        
        # Show results
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'forecast.generation.wizard',
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
            'context': {'show_results': True}
        }
    
    def _send_notifications(self, forecast_count, error_count):
        """Send notifications about forecast generation results"""
        try:
            # Get users with forecast manager access
            manager_group = self.env.ref('supply_chain_forecast.group_supply_chain_forecast_manager')
            users = manager_group.users
            
            if not users:
                return
            
            # Create notification message
            message = f"""
            Forecast Generation Completed
            
            Forecasts Generated: {forecast_count}
            Errors: {error_count}
            
            Generated by: {self.env.user.name}
            Date: {fields.Datetime.now()}
            """
            
            # Send notifications
            for user in users:
                if user.id != self.env.user.id:  # Don't notify self
                    self.env['mail.message'].create({
                        'model': 'res.users',
                        'res_id': user.id,
                        'message_type': 'notification',
                        'subject': 'Forecast Generation Completed',
                        'body': message,
                        'author_id': self.env.user.partner_id.id,
                    })
                    
        except Exception as e:
            _logger.error(f"Error sending notifications: {str(e)}")
    
    def action_view_generated_forecasts(self):
        """View the generated forecasts"""
        self.ensure_one()
        
        return {
            'type': 'ir.actions.act_window',
            'name': _('Generated Forecasts'),
            'res_model': 'forecast.plan',
            'view_mode': 'tree,form',
            'domain': [
                ('date', '>=', self.start_date),
                ('date', '<=', self.end_date),
                ('user_id', '=', self.env.user.id)
            ],
            'context': {'default_start_date': self.start_date, 'default_end_date': self.end_date}
        }
    
    def action_close(self):
        """Close the wizard"""
        return {'type': 'ir.actions.act_window_close'}
