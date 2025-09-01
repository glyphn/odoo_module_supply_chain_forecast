# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
import logging
import math

_logger = logging.getLogger(__name__)

class ForecastAccuracy(models.Model):
    """
    Forecast accuracy model that tracks forecast performance and calculates
    accuracy metrics for continuous improvement.
    """
    _name = 'forecast.accuracy'
    _description = 'Forecast Accuracy'
    _order = 'forecast_date desc'
    _rec_name = 'display_name'

    # Basic Information
    name = fields.Char('Accuracy Record Name', required=True, default=lambda self: _('New'))
    display_name = fields.Char('Display Name', compute='_compute_display_name', store=True)
    
    # Related Records
    forecast_plan_id = fields.Many2one('forecast.plan', string='Forecast Plan', required=True)
    product_id = fields.Many2one('product.product', string='Product', related='forecast_plan_id.product_id', store=True)
    location_id = fields.Many2one('stock.location', string='Location', related='forecast_plan_id.location_id', store=True)
    
    # Forecast Data
    forecasted_quantity = fields.Float('Forecasted Quantity', digits=(16, 2), required=True)
    actual_quantity = fields.Float('Actual Quantity', digits=(16, 2))
    forecast_date = fields.Date('Forecast Date', required=True)
    actual_date = fields.Date('Actual Date')
    
    # Accuracy Metrics
    accuracy_percentage = fields.Float('Accuracy (%)', digits=(5, 2), compute='_compute_accuracy_metrics', store=True)
    absolute_error = fields.Float('Absolute Error', digits=(16, 2), compute='_compute_accuracy_metrics', store=True)
    percentage_error = fields.Float('Percentage Error (%)', digits=(5, 2), compute='_compute_accuracy_metrics', store=True)
    mean_absolute_error = fields.Float('Mean Absolute Error', digits=(16, 2))
    mean_absolute_percentage_error = fields.Float('MAPE (%)', digits=(5, 2))
    
    # Method Information
    method_used = fields.Char('Method Used', required=True)
    parameters_used = fields.Text('Parameters Used')
    
    # Status
    state = fields.Selection([
        ('pending', 'Pending'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled')
    ], string='Status', default='pending', tracking=True)
    
    # User Information
    user_id = fields.Many2one('res.users', string='Created By', default=lambda self: self.env.user)
    completed_by = fields.Many2one('res.users', string='Completed By')
    completed_date = fields.Datetime('Completed Date')
    
    # Notes
    notes = fields.Text('Notes')
    
    @api.depends('forecast_plan_id.product_id', 'forecast_date')
    def _compute_display_name(self):
        """Compute the display name for the accuracy record"""
        for record in self:
            if record.product_id and record.forecast_date:
                record.display_name = f"{record.product_id.name} - {record.forecast_date}"
            else:
                record.display_name = record.name or _('New Accuracy Record')
    
    @api.depends('forecasted_quantity', 'actual_quantity')
    def _compute_accuracy_metrics(self):
        """Compute accuracy metrics when actual quantity is updated"""
        for record in self:
            if record.actual_quantity is not None and record.forecasted_quantity > 0:
                # Calculate absolute error
                record.absolute_error = abs(record.actual_quantity - record.forecasted_quantity)
                
                # Calculate percentage error
                if record.actual_quantity > 0:
                    record.percentage_error = ((record.actual_quantity - record.forecasted_quantity) / record.actual_quantity) * 100
                else:
                    record.percentage_error = 0.0
                
                # Calculate accuracy percentage
                if record.actual_quantity > 0:
                    accuracy = max(0, 100 - abs(record.percentage_error))
                    record.accuracy_percentage = min(100, accuracy)
                else:
                    record.accuracy_percentage = 100.0 if record.forecasted_quantity == 0 else 0.0
            else:
                record.absolute_error = 0.0
                record.percentage_error = 0.0
                record.accuracy_percentage = 0.0
    
    @api.model
    def create(self, vals):
        """Override create to generate sequence for name"""
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('forecast.accuracy') or _('New')
        return super(ForecastAccuracy, self).create(vals)
    
    def action_update_actual_quantity(self):
        """Update actual quantity and recalculate accuracy"""
        self.ensure_one()
        
        return {
            'type': 'ir.actions.act_window',
            'name': _('Update Actual Quantity'),
            'res_model': 'forecast.accuracy.update.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_accuracy_id': self.id},
        }
    
    def action_complete_accuracy(self):
        """Mark accuracy record as completed"""
        self.ensure_one()
        
        if not self.actual_quantity:
            raise UserError(_('Actual quantity must be set before completing the accuracy record.'))
        
        self.write({
            'state': 'completed',
            'completed_by': self.env.user.id,
            'completed_date': fields.Datetime.now(),
            'actual_date': fields.Date.today(),
        })
        
        # Update forecast plan accuracy
        self._update_forecast_plan_accuracy()
        
        return True
    
    def _update_forecast_plan_accuracy(self):
        """Update the related forecast plan with accuracy information"""
        self.ensure_one()
        
        if self.forecast_plan_id:
            self.forecast_plan_id.write({
                'actual_quantity': self.actual_quantity,
                'forecast_accuracy': self.accuracy_percentage,
                'forecast_error': self.absolute_error,
            })
    
    @api.model
    def calculate_mape(self, product_id=None, location_id=None, date_from=None, date_to=None):
        """Calculate Mean Absolute Percentage Error for a product/location"""
        domain = [('state', '=', 'completed'), ('actual_quantity', '>', 0)]
        
        if product_id:
            domain.append(('product_id', '=', product_id))
        if location_id:
            domain.append(('location_id', '=', location_id))
        if date_from:
            domain.append(('forecast_date', '>=', date_from))
        if date_to:
            domain.append(('forecast_date', '<=', date_to))
        
        records = self.search(domain)
        
        if not records:
            return 0.0
        
        # Calculate MAPE
        total_mape = 0.0
        valid_records = 0
        
        for record in records:
            if record.actual_quantity > 0:
                mape = abs((record.actual_quantity - record.forecasted_quantity) / record.actual_quantity) * 100
                total_mape += mape
                valid_records += 1
        
        return total_mape / valid_records if valid_records > 0 else 0.0
    
    @api.model
    def calculate_mae(self, product_id=None, location_id=None, date_from=None, date_to=None):
        """Calculate Mean Absolute Error for a product/location"""
        domain = [('state', '=', 'completed')]
        
        if product_id:
            domain.append(('product_id', '=', product_id))
        if location_id:
            domain.append(('location_id', '=', location_id))
        if date_from:
            domain.append(('forecast_date', '>=', date_from))
        if date_to:
            domain.append(('forecast_date', '<=', date_to))
        
        records = self.search(domain)
        
        if not records:
            return 0.0
        
        total_mae = sum(records.mapped('absolute_error'))
        return total_mae / len(records)
    
    @api.model
    def get_accuracy_summary(self, product_id=None, location_id=None, period_days=30):
        """Get accuracy summary for dashboard"""
        from datetime import datetime, timedelta
        
        end_date = datetime.now()
        start_date = end_date - timedelta(days=period_days)
        
        domain = [
            ('state', '=', 'completed'),
            ('forecast_date', '>=', start_date.date()),
            ('forecast_date', '<=', end_date.date())
        ]
        
        if product_id:
            domain.append(('product_id', '=', product_id))
        if location_id:
            domain.append(('location_id', '=', location_id))
        
        records = self.search(domain)
        
        if not records:
            return {
                'total_forecasts': 0,
                'average_accuracy': 0.0,
                'mape': 0.0,
                'mae': 0.0,
                'high_accuracy_count': 0,
                'low_accuracy_count': 0,
            }
        
        # Calculate summary statistics
        total_forecasts = len(records)
        average_accuracy = sum(records.mapped('accuracy_percentage')) / total_forecasts
        mape = self.calculate_mape(product_id, location_id, start_date.date(), end_date.date())
        mae = self.calculate_mae(product_id, location_id, start_date.date(), end_date.date())
        
        # Count high/low accuracy forecasts
        high_accuracy = records.filtered(lambda r: r.accuracy_percentage >= 80)
        low_accuracy = records.filtered(lambda r: r.accuracy_percentage < 60)
        
        return {
            'total_forecasts': total_forecasts,
            'average_accuracy': average_accuracy,
            'mape': mape,
            'mae': mae,
            'high_accuracy_count': len(high_accuracy),
            'low_accuracy_count': len(low_accuracy),
        }
    
    def name_get(self):
        """Custom name display for accuracy records"""
        result = []
        for record in self:
            name = f"{record.product_id.name} - {record.forecast_date} ({record.accuracy_percentage:.1f}%)"
            result.append((record.id, name))
        return result
