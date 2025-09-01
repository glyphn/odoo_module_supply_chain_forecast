# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
import logging
import json

_logger = logging.getLogger(__name__)

class ForecastSimulation(models.Model):
    """
    Forecast simulation model that allows users to run what-if scenarios
    and compare different forecasting parameters and methods.
    """
    _name = 'forecast.simulation'
    _description = 'Forecast Simulation'
    _order = 'create_date desc'
    _rec_name = 'display_name'

    # Basic Information
    name = fields.Char('Simulation Name', required=True, default=lambda self: _('New'))
    display_name = fields.Char('Display Name', compute='_compute_display_name', store=True)
    description = fields.Text('Description')
    
    # Simulation Parameters
    product_id = fields.Many2one('product.product', string='Product', required=True)
    location_id = fields.Many2one('stock.location', string='Location', required=True)
    warehouse_id = fields.Many2one('stock.warehouse', string='Warehouse', related='location_id.warehouse_id', store=True)
    
    # Base Forecast
    base_forecast_plan_id = fields.Many2one('forecast.plan', string='Base Forecast Plan')
    base_forecast_method_id = fields.Many2one('forecast.method', string='Base Forecast Method')
    base_forecast_parameter_id = fields.Many2one('forecast.parameter', string='Base Forecast Parameters')
    
    # Simulation Scenarios
    simulation_scenario_ids = fields.One2many('forecast.simulation.scenario', 'simulation_id', string='Simulation Scenarios')
    
    # Simulation Results
    best_scenario_id = fields.Many2one('forecast.simulation.scenario', string='Best Scenario', compute='_compute_best_scenario')
    worst_scenario_id = fields.Many2one('forecast.simulation.scenario', string='Worst Scenario', compute='_compute_best_scenario')
    
    # Performance Metrics
    total_scenarios = fields.Integer('Total Scenarios', compute='_compute_scenario_stats')
    completed_scenarios = fields.Integer('Completed Scenarios', compute='_compute_scenario_stats')
    average_accuracy = fields.Float('Average Accuracy (%)', digits=(5, 2), compute='_compute_scenario_stats')
    
    # Status and Workflow
    state = fields.Selection([
        ('draft', 'Draft'),
        ('running', 'Running'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled')
    ], string='Status', default='draft', tracking=True)
    
    # User Information
    user_id = fields.Many2one('res.users', string='Created By', default=lambda self: self.env.user)
    completed_by = fields.Many2one('res.users', string='Completed By')
    completed_date = fields.Datetime('Completed Date')
    
    # Dates
    simulation_date = fields.Date('Simulation Date', default=fields.Date.today)
    start_date = fields.Date('Start Date')
    end_date = fields.Date('End Date')
    
    # Notes
    notes = fields.Text('Notes')
    
    @api.depends('product_id', 'name')
    def _compute_display_name(self):
        """Compute the display name for the simulation"""
        for record in self:
            if record.product_id and record.name:
                record.display_name = f"{record.name} - {record.product_id.name}"
            else:
                record.display_name = record.name or _('New Simulation')
    
    @api.depends('simulation_scenario_ids')
    def _compute_best_scenario(self):
        """Compute best and worst scenarios based on accuracy"""
        for record in self:
            completed_scenarios = record.simulation_scenario_ids.filtered(lambda s: s.state == 'completed')
            
            if completed_scenarios:
                # Find best scenario (highest accuracy)
                best_scenario = max(completed_scenarios, key=lambda s: s.forecast_accuracy or 0)
                record.best_scenario_id = best_scenario.id
                
                # Find worst scenario (lowest accuracy)
                worst_scenario = min(completed_scenarios, key=lambda s: s.forecast_accuracy or 0)
                record.worst_scenario_id = worst_scenario.id
            else:
                record.best_scenario_id = False
                record.worst_scenario_id = False
    
    @api.depends('simulation_scenario_ids', 'simulation_scenario_ids.state', 'simulation_scenario_ids.forecast_accuracy')
    def _compute_scenario_stats(self):
        """Compute simulation statistics"""
        for record in self:
            scenarios = record.simulation_scenario_ids
            record.total_scenarios = len(scenarios)
            record.completed_scenarios = len(scenarios.filtered(lambda s: s.state == 'completed'))
            
            completed_scenarios = scenarios.filtered(lambda s: s.state == 'completed' and s.forecast_accuracy > 0)
            if completed_scenarios:
                record.average_accuracy = sum(completed_scenarios.mapped('forecast_accuracy')) / len(completed_scenarios)
            else:
                record.average_accuracy = 0.0
    
    @api.model
    def create(self, vals):
        """Override create to generate sequence for name"""
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('forecast.simulation') or _('New')
        return super(ForecastSimulation, self).create(vals)
    
    def action_run_simulation(self):
        """Run the simulation with all scenarios"""
        self.ensure_one()
        
        if not self.simulation_scenario_ids:
            raise UserError(_('No scenarios defined for this simulation.'))
        
        self.write({'state': 'running'})
        
        # Run each scenario
        for scenario in self.simulation_scenario_ids:
            try:
                scenario.action_run_scenario()
            except Exception as e:
                _logger.error(f"Error running scenario {scenario.name}: {str(e)}")
                scenario.write({
                    'state': 'failed',
                    'error_message': str(e)
                })
        
        # Check if all scenarios completed
        if all(scenario.state in ['completed', 'failed'] for scenario in self.simulation_scenario_ids):
            self.write({
                'state': 'completed',
                'completed_by': self.env.user.id,
                'completed_date': fields.Datetime.now()
            })
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Simulation Started'),
                'message': _('Simulation is running. Check the scenarios for results.'),
                'type': 'info',
            }
        }
    
    def action_cancel_simulation(self):
        """Cancel the simulation"""
        self.ensure_one()
        
        self.write({
            'state': 'cancelled',
            'completed_date': fields.Datetime.now()
        })
        
        # Cancel running scenarios
        running_scenarios = self.simulation_scenario_ids.filtered(lambda s: s.state == 'running')
        running_scenarios.write({'state': 'cancelled'})
        
        return True
    
    def action_view_scenarios(self):
        """View all scenarios for this simulation"""
        self.ensure_one()
        
        return {
            'type': 'ir.actions.act_window',
            'name': _('Simulation Scenarios'),
            'res_model': 'forecast.simulation.scenario',
            'view_mode': 'tree,form',
            'domain': [('simulation_id', '=', self.id)],
            'context': {'default_simulation_id': self.id},
        }
    
    def action_compare_scenarios(self):
        """Compare all scenarios in a chart view"""
        self.ensure_one()
        
        return {
            'type': 'ir.actions.act_window',
            'name': _('Compare Scenarios'),
            'res_model': 'forecast.simulation.scenario',
            'view_mode': 'graph,pivot',
            'domain': [('simulation_id', '=', self.id), ('state', '=', 'completed')],
            'context': {
                'default_simulation_id': self.id,
                'graph_measure': 'forecast_accuracy',
                'graph_mode': 'bar',
            },
        }
    
    def action_apply_best_scenario(self):
        """Apply the best scenario to create a new forecast plan"""
        self.ensure_one()
        
        if not self.best_scenario_id:
            raise UserError(_('No best scenario available. Run the simulation first.'))
        
        best_scenario = self.best_scenario_id
        
        # Create new forecast plan with best scenario parameters
        forecast_plan = self.env['forecast.plan'].create({
            'product_id': self.product_id.id,
            'location_id': self.location_id.id,
            'forecast_method_id': best_scenario.forecast_method_id.id,
            'forecast_parameter_id': best_scenario.forecast_parameter_id.id,
            'period_type': 'monthly',
            'name': f"Simulation Best - {self.name}",
            'notes': f"Applied from simulation {self.name} - Best scenario: {best_scenario.name}",
        })
        
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'forecast.plan',
            'res_id': forecast_plan.id,
            'view_mode': 'form',
            'target': 'current',
        }
    
    def name_get(self):
        """Custom name display for simulations"""
        result = []
        for record in self:
            name = f"{record.name} - {record.product_id.name}"
            result.append((record.id, name))
        return result


class ForecastSimulationScenario(models.Model):
    """
    Individual scenario within a forecast simulation
    """
    _name = 'forecast.simulation.scenario'
    _description = 'Forecast Simulation Scenario'
    _order = 'sequence, name'

    # Basic Information
    name = fields.Char('Scenario Name', required=True)
    description = fields.Text('Description')
    sequence = fields.Integer('Sequence', default=10)
    
    # Parent Simulation
    simulation_id = fields.Many2one('forecast.simulation', string='Simulation', required=True, ondelete='cascade')
    
    # Scenario Parameters
    forecast_method_id = fields.Many2one('forecast.method', string='Forecast Method', required=True)
    forecast_parameter_id = fields.Many2one('forecast.parameter', string='Forecast Parameters')
    
    # Custom Parameters (for parameter variations)
    custom_alpha = fields.Float('Custom Alpha', help='Override alpha parameter')
    custom_beta = fields.Float('Custom Beta', help='Override beta parameter')
    custom_window_size = fields.Integer('Custom Window Size', help='Override window size')
    
    # Results
    forecasted_quantity = fields.Float('Forecasted Quantity', digits=(16, 2))
    forecast_accuracy = fields.Float('Forecast Accuracy (%)', digits=(5, 2))
    confidence_level = fields.Float('Confidence Level (%)', digits=(5, 2))
    
    # Status
    state = fields.Selection([
        ('draft', 'Draft'),
        ('running', 'Running'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled')
    ], string='Status', default='draft', tracking=True)
    
    # Error Information
    error_message = fields.Text('Error Message')
    
    # Timestamps
    start_time = fields.Datetime('Start Time')
    end_time = fields.Datetime('End Time')
    duration_seconds = fields.Float('Duration (Seconds)', compute='_compute_duration')
    
    @api.depends('start_time', 'end_time')
    def _compute_duration(self):
        """Compute scenario execution duration"""
        for record in self:
            if record.start_time and record.end_time:
                duration = (record.end_time - record.start_time).total_seconds()
                record.duration_seconds = duration
            else:
                record.duration_seconds = 0.0
    
    def action_run_scenario(self):
        """Run this individual scenario"""
        self.ensure_one()
        
        if self.state != 'draft':
            raise UserError(_('Only draft scenarios can be run.'))
        
        self.write({
            'state': 'running',
            'start_time': fields.Datetime.now()
        })
        
        try:
            # Get historical data
            historical_data = self._get_historical_data()
            
            if not historical_data:
                raise UserError(_('No historical data available for forecasting.'))
            
            # Prepare parameters with custom overrides
            parameters = self._prepare_parameters()
            
            # Generate forecast
            forecast_result = self.forecast_method_id._generate_forecast(
                historical_data, 
                parameters
            )
            
            # Update results
            self.write({
                'forecasted_quantity': forecast_result.get('forecasted_quantity', 0.0),
                'confidence_level': forecast_result.get('confidence_level', 95.0),
                'forecast_accuracy': 0.0,  # Will be calculated when actual data is available
                'state': 'completed',
                'end_time': fields.Datetime.now()
            })
            
        except Exception as e:
            _logger.error(f"Error running scenario {self.name}: {str(e)}")
            self.write({
                'state': 'failed',
                'error_message': str(e),
                'end_time': fields.Datetime.now()
            })
            raise
    
    def _get_historical_data(self):
        """Get historical data for the simulation product/location"""
        # Similar to forecast_plan._get_historical_data but for simulation
        from datetime import datetime, timedelta
        from collections import defaultdict
        
        end_date = self.simulation_id.simulation_date
        start_date = end_date - timedelta(days=365)  # 1 year of data
        
        sale_lines = self.env['sale.order.line'].search([
            ('product_id', '=', self.simulation_id.product_id.id),
            ('order_id.date_order', '>=', start_date),
            ('order_id.date_order', '<=', end_date),
            ('order_id.state', 'in', ['sale', 'done'])
        ])
        
        historical_data = defaultdict(float)
        for line in sale_lines:
            period_key = self._get_period_key(line.order_id.date_order)
            historical_data[period_key] += line.product_uom_qty
        
        return dict(historical_data)
    
    def _get_period_key(self, date):
        """Get period key based on period type"""
        # Default to monthly for simulations
        return date.month
    
    def _prepare_parameters(self):
        """Prepare parameters with custom overrides"""
        parameters = self.forecast_parameter_id or self.env['forecast.parameter'].create({})
        
        # Apply custom overrides
        if self.custom_alpha is not None:
            parameters.alpha = self.custom_alpha
        if self.custom_beta is not None:
            parameters.beta = self.custom_beta
        if self.custom_window_size is not None:
            parameters.window_size = self.custom_window_size
        
        return parameters
    
    def name_get(self):
        """Custom name display for scenarios"""
        result = []
        for record in self:
            name = f"{record.name} ({record.forecast_method_id.name})"
            result.append((record.id, name))
        return result
