# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
import logging

_logger = logging.getLogger(__name__)

class ProductForecast(models.Model):
    """
    Product forecast model that extends product.product with forecasting
    capabilities and inventory optimization features.
    """
    _inherit = 'product.product'

    # Forecasting Configuration
    forecast_enabled = fields.Boolean('Enable Forecasting', default=False,
                                    help='Enable demand forecasting for this product')
    forecast_method_id = fields.Many2one('forecast.method', string='Default Forecast Method')
    forecast_parameter_id = fields.Many2one('forecast.parameter', string='Default Forecast Parameters')
    
    # Inventory Optimization
    reorder_point = fields.Float('Reorder Point', digits=(16, 2),
                               help='Minimum stock level to trigger replenishment')
    safety_stock = fields.Float('Safety Stock', digits=(16, 2),
                              help='Buffer stock to handle demand variability')
    max_stock = fields.Float('Maximum Stock', digits=(16, 2),
                           help='Maximum stock level to avoid overstocking')
    
    # Lead Time and Supplier
    supplier_lead_time = fields.Integer('Supplier Lead Time (Days)', default=30)
    preferred_supplier_id = fields.Many2one('res.partner', string='Preferred Supplier',
                                          domain=[('supplier_rank', '>', 0)])
    
    # Cost Parameters
    unit_cost = fields.Float('Unit Cost', digits=(16, 2))
    setup_cost = fields.Float('Setup Cost', digits=(16, 2), default=0.0)
    holding_cost_rate = fields.Float('Holding Cost Rate (%)', default=20.0,
                                   help='Annual holding cost as percentage of unit cost')
    
    # Performance Metrics
    forecast_accuracy = fields.Float('Forecast Accuracy (%)', digits=(5, 2), compute='_compute_forecast_accuracy')
    stockout_risk = fields.Float('Stockout Risk (%)', digits=(5, 2), compute='_compute_stockout_risk')
    turnover_rate = fields.Float('Inventory Turnover Rate', digits=(5, 2), compute='_compute_turnover_rate')
    
    # Related Records
    forecast_plan_ids = fields.One2many('forecast.plan', 'product_id', string='Forecast Plans')
    replenishment_proposal_ids = fields.One2many('replenishment.proposal', 'product_id', string='Replenishment Proposals')
    
    @api.depends('forecast_plan_ids.forecast_accuracy')
    def _compute_forecast_accuracy(self):
        """Compute average forecast accuracy for the product"""
        for product in self:
            plans = product.forecast_plan_ids.filtered(lambda p: p.forecast_accuracy > 0)
            if plans:
                product.forecast_accuracy = sum(plans.mapped('forecast_accuracy')) / len(plans)
            else:
                product.forecast_accuracy = 0.0
    
    @api.depends('qty_available', 'reorder_point')
    def _compute_stockout_risk(self):
        """Compute stockout risk based on current stock vs reorder point"""
        for product in self:
            if product.reorder_point > 0:
                if product.qty_available <= 0:
                    product.stockout_risk = 100.0
                elif product.qty_available < product.reorder_point:
                    # Calculate risk based on how close to stockout
                    risk_percentage = ((product.reorder_point - product.qty_available) / product.reorder_point) * 100
                    product.stockout_risk = min(100.0, risk_percentage)
                else:
                    product.stockout_risk = 0.0
            else:
                product.stockout_risk = 0.0
    
    @api.depends('qty_available', 'unit_cost')
    def _compute_turnover_rate(self):
        """Compute inventory turnover rate"""
        for product in self:
            # This is a simplified calculation - in practice, you'd use actual sales data
            if product.qty_available > 0 and product.unit_cost > 0:
                # Estimate based on average monthly demand
                avg_monthly_demand = self._get_average_monthly_demand()
                if avg_monthly_demand > 0:
                    product.turnover_rate = (avg_monthly_demand * 12) / product.qty_available
                else:
                    product.turnover_rate = 0.0
            else:
                product.turnover_rate = 0.0
    
    def _get_average_monthly_demand(self):
        """Get average monthly demand from historical data"""
        self.ensure_one()
        
        # Get sales data from the last 12 months
        from datetime import datetime, timedelta
        end_date = datetime.now()
        start_date = end_date - timedelta(days=365)
        
        sale_lines = self.env['sale.order.line'].search([
            ('product_id', '=', self.id),
            ('order_id.date_order', '>=', start_date),
            ('order_id.date_order', '<=', end_date),
            ('order_id.state', 'in', ['sale', 'done'])
        ])
        
        total_quantity = sum(sale_lines.mapped('product_uom_qty'))
        return total_quantity / 12  # Average monthly demand
    
    def action_generate_forecast(self):
        """Generate forecast for this product"""
        self.ensure_one()
        
        if not self.forecast_enabled:
            raise UserError(_('Forecasting is not enabled for this product.'))
        
        # Create forecast plan
        forecast_plan = self.env['forecast.plan'].create({
            'product_id': self.id,
            'location_id': self.env['stock.location'].search([('usage', '=', 'internal')], limit=1).id,
            'forecast_method_id': self.forecast_method_id.id if self.forecast_method_id else False,
            'forecast_parameter_id': self.forecast_parameter_id.id if self.forecast_parameter_id else False,
            'period_type': 'monthly',
        })
        
        # Generate forecast
        forecast_plan.action_generate_forecast()
        
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'forecast.plan',
            'res_id': forecast_plan.id,
            'view_mode': 'form',
            'target': 'current',
        }
    
    def action_view_forecasts(self):
        """View all forecasts for this product"""
        self.ensure_one()
        
        return {
            'type': 'ir.actions.act_window',
            'name': _('Forecasts for %s') % self.name,
            'res_model': 'forecast.plan',
            'view_mode': 'tree,form',
            'domain': [('product_id', '=', self.id)],
            'context': {'default_product_id': self.id},
        }
    
    def action_view_replenishment_proposals(self):
        """View replenishment proposals for this product"""
        self.ensure_one()
        
        return {
            'type': 'ir.actions.act_window',
            'name': _('Replenishment Proposals for %s') % self.name,
            'res_model': 'replenishment.proposal',
            'view_mode': 'tree,form',
            'domain': [('product_id', '=', self.id)],
            'context': {'default_product_id': self.id},
        }
    
    def action_optimize_inventory(self):
        """Optimize inventory parameters for this product"""
        self.ensure_one()
        
        # Calculate optimal reorder point and safety stock
        avg_demand = self._get_average_monthly_demand()
        lead_time_demand = avg_demand * (self.supplier_lead_time / 30)
        
        # Simple safety stock calculation (can be enhanced with statistical methods)
        safety_stock = avg_demand * 0.5  # 50% of average monthly demand
        
        # Update inventory parameters
        self.write({
            'reorder_point': lead_time_demand + safety_stock,
            'safety_stock': safety_stock,
            'max_stock': (avg_demand * 3) + safety_stock,  # 3 months of demand + safety stock
        })
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Inventory Optimized'),
                'message': _('Inventory parameters have been optimized for %s.') % self.name,
                'type': 'success',
            }
        }
