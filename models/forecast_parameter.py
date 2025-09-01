# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
import logging
import math

_logger = logging.getLogger(__name__)

class ForecastParameter(models.Model):
    """
    Forecast parameter model that stores configuration parameters
    for forecasting algorithms and inventory optimization.
    """
    _name = 'forecast.parameter'
    _description = 'Forecast Parameters'
    _order = 'name'

    # Basic Information
    name = fields.Char('Parameter Set Name', required=True)
    code = fields.Char('Parameter Code', required=True, unique=True)
    description = fields.Text('Description')
    
    # Forecast Configuration
    forecast_horizon = fields.Integer('Forecast Horizon (Periods)', default=12,
                                    help='Number of periods to forecast ahead')
    historical_periods = fields.Integer('Historical Periods', default=24,
                                      help='Number of historical periods to use for forecasting')
    confidence_level = fields.Float('Confidence Level (%)', default=95.0,
                                  help='Default confidence level for forecasts')
    
    # Algorithm Parameters
    window_size = fields.Integer('Moving Average Window Size', default=3,
                               help='Window size for moving average calculations')
    alpha = fields.Float('Alpha (Smoothing Factor)', default=0.3,
                        help='Smoothing factor for exponential smoothing (0-1)')
    beta = fields.Float('Beta (Trend Factor)', default=0.1,
                       help='Trend factor for double exponential smoothing (0-1)')
    gamma = fields.Float('Gamma (Seasonal Factor)', default=0.1,
                        help='Seasonal factor for triple exponential smoothing (0-1)')
    
    # ARIMA Parameters
    p_order = fields.Integer('AR Order (p)', default=1,
                           help='Autoregressive order for ARIMA')
    d_order = fields.Integer('Differencing Order (d)', default=1,
                           help='Differencing order for ARIMA')
    q_order = fields.Integer('MA Order (q)', default=1,
                           help='Moving average order for ARIMA')
    
    # Seasonal Parameters
    seasonal_period = fields.Integer('Seasonal Period', default=12,
                                   help='Seasonal period for seasonal decomposition')
    
    # Inventory Optimization Parameters
    lead_time_days = fields.Integer('Lead Time (Days)', default=30,
                                  help='Supplier lead time in days')
    safety_stock_percentage = fields.Float('Safety Stock (%)', default=20.0,
                                         help='Safety stock as percentage of forecasted demand')
    reorder_point_buffer = fields.Float('Reorder Point Buffer (%)', default=10.0,
                                      help='Additional buffer for reorder point calculation')
    
    # Service Level Parameters
    service_level = fields.Float('Service Level (%)', default=95.0,
                               help='Target service level for inventory planning')
    stockout_cost = fields.Float('Stockout Cost', default=100.0,
                               help='Cost per unit of stockout')
    holding_cost_percentage = fields.Float('Holding Cost (%)', default=20.0,
                                         help='Annual holding cost as percentage of product cost')
    
    # Economic Order Quantity Parameters
    setup_cost = fields.Float('Setup Cost', default=50.0,
                            help='Cost per order setup')
    annual_demand = fields.Float('Annual Demand', default=1000.0,
                               help='Annual demand for EOQ calculation')
    
    # Advanced Parameters
    min_order_quantity = fields.Float('Minimum Order Quantity', default=1.0,
                                    help='Minimum quantity for orders')
    max_order_quantity = fields.Float('Maximum Order Quantity', default=10000.0,
                                    help='Maximum quantity for orders')
    lot_size_multiple = fields.Float('Lot Size Multiple', default=1.0,
                                   help='Order quantity must be multiple of this value')
    
    # Seasonal Factors
    january_factor = fields.Float('January Factor', default=1.0)
    february_factor = fields.Float('February Factor', default=1.0)
    march_factor = fields.Float('March Factor', default=1.0)
    april_factor = fields.Float('April Factor', default=1.0)
    may_factor = fields.Float('May Factor', default=1.0)
    june_factor = fields.Float('June Factor', default=1.0)
    july_factor = fields.Float('July Factor', default=1.0)
    august_factor = fields.Float('August Factor', default=1.0)
    september_factor = fields.Float('September Factor', default=1.0)
    october_factor = fields.Float('October Factor', default=1.0)
    november_factor = fields.Float('November Factor', default=1.0)
    december_factor = fields.Float('December Factor', default=1.0)
    
    # Status and Configuration
    active = fields.Boolean('Active', default=True)
    is_default = fields.Boolean('Default Parameters', default=False)
    
    # User and Timestamps
    user_id = fields.Many2one('res.users', string='Created By', default=lambda self: self.env.user)
    create_date = fields.Datetime('Created Date', readonly=True)
    write_date = fields.Datetime('Last Updated', readonly=True)
    
    # Related Records
    forecast_plan_ids = fields.One2many('forecast.plan', 'forecast_parameter_id', string='Forecast Plans')
    
    @api.constrains('alpha', 'beta', 'gamma')
    def _check_smoothing_factors(self):
        """Validate smoothing factors are between 0 and 1"""
        for record in self:
            if record.alpha < 0 or record.alpha > 1:
                raise ValidationError(_('Alpha must be between 0 and 1'))
            if record.beta < 0 or record.beta > 1:
                raise ValidationError(_('Beta must be between 0 and 1'))
            if record.gamma < 0 or record.gamma > 1:
                raise ValidationError(_('Gamma must be between 0 and 1'))
    
    @api.constrains('confidence_level', 'service_level')
    def _check_percentage_values(self):
        """Validate percentage values are between 0 and 100"""
        for record in self:
            if record.confidence_level < 0 or record.confidence_level > 100:
                raise ValidationError(_('Confidence level must be between 0 and 100'))
            if record.service_level < 0 or record.service_level > 100:
                raise ValidationError(_('Service level must be between 0 and 100'))
    
    @api.constrains('forecast_horizon', 'historical_periods')
    def _check_period_values(self):
        """Validate period values are positive"""
        for record in self:
            if record.forecast_horizon <= 0:
                raise ValidationError(_('Forecast horizon must be greater than 0'))
            if record.historical_periods <= 0:
                raise ValidationError(_('Historical periods must be greater than 0'))
    
    def get_seasonal_factor(self, month):
        """
        Get seasonal factor for a specific month
        
        Args:
            month (int): Month number (1-12)
            
        Returns:
            float: Seasonal factor for the month
        """
        self.ensure_one()
        
        seasonal_factors = {
            1: self.january_factor,
            2: self.february_factor,
            3: self.march_factor,
            4: self.april_factor,
            5: self.may_factor,
            6: self.june_factor,
            7: self.july_factor,
            8: self.august_factor,
            9: self.september_factor,
            10: self.october_factor,
            11: self.november_factor,
            12: self.december_factor,
        }
        
        return seasonal_factors.get(month, 1.0)
    
    def calculate_economic_order_quantity(self, annual_demand=None, setup_cost=None, holding_cost=None):
        """
        Calculate Economic Order Quantity (EOQ)
        
        Args:
            annual_demand (float): Annual demand quantity
            setup_cost (float): Cost per order setup
            holding_cost (float): Annual holding cost per unit
            
        Returns:
            float: Economic order quantity
        """
        self.ensure_one()
        
        # Use parameters if not provided
        demand = annual_demand or self.annual_demand
        setup = setup_cost or self.setup_cost
        holding = holding_cost or (self.holding_cost_percentage / 100.0)
        
        if demand <= 0 or setup <= 0 or holding <= 0:
            return 0.0
        
        # EOQ formula: sqrt((2 * D * S) / H)
        eoq = math.sqrt((2 * demand * setup) / holding)
        
        # Apply lot size multiple
        if self.lot_size_multiple > 1:
            eoq = math.ceil(eoq / self.lot_size_multiple) * self.lot_size_multiple
        
        # Apply min/max constraints
        eoq = max(self.min_order_quantity, min(eoq, self.max_order_quantity))
        
        return eoq
    
    def calculate_reorder_point(self, daily_demand, lead_time=None, safety_stock=None):
        """
        Calculate reorder point
        
        Args:
            daily_demand (float): Average daily demand
            lead_time (float): Lead time in days
            safety_stock (float): Safety stock quantity
            
        Returns:
            float: Reorder point quantity
        """
        self.ensure_one()
        
        # Use parameters if not provided
        lt = lead_time or self.lead_time_days
        ss = safety_stock or (daily_demand * self.safety_stock_percentage / 100.0)
        
        # Reorder point = Lead time demand + Safety stock
        lead_time_demand = daily_demand * lt
        reorder_point = lead_time_demand + ss
        
        # Apply buffer
        buffer = reorder_point * self.reorder_point_buffer / 100.0
        reorder_point += buffer
        
        return max(0, reorder_point)
    
    def calculate_safety_stock(self, demand_std_dev, lead_time_std_dev=None, service_level=None):
        """
        Calculate safety stock using service level approach
        
        Args:
            demand_std_dev (float): Standard deviation of demand
            lead_time_std_dev (float): Standard deviation of lead time
            service_level (float): Target service level (0-1)
            
        Returns:
            float: Safety stock quantity
        """
        self.ensure_one()
        
        # Use parameters if not provided
        service = service_level or (self.service_level / 100.0)
        lt_std = lead_time_std_dev or 0
        
        # Z-score for service level (simplified)
        z_scores = {
            0.90: 1.28,
            0.95: 1.65,
            0.98: 2.05,
            0.99: 2.33
        }
        z_score = z_scores.get(round(service, 2), 1.65)
        
        # Safety stock formula
        safety_stock = z_score * math.sqrt(demand_std_dev**2 + lt_std**2)
        
        return max(0, safety_stock)
    
    def apply_seasonal_adjustment(self, base_forecast, month):
        """
        Apply seasonal adjustment to base forecast
        
        Args:
            base_forecast (float): Base forecast quantity
            month (int): Month number (1-12)
            
        Returns:
            float: Seasonally adjusted forecast
        """
        self.ensure_one()
        
        seasonal_factor = self.get_seasonal_factor(month)
        return base_forecast * seasonal_factor
    
    def get_parameter_summary(self):
        """
        Get a summary of key parameters
        
        Returns:
            dict: Parameter summary
        """
        self.ensure_one()
        
        return {
            'name': self.name,
            'forecast_horizon': self.forecast_horizon,
            'confidence_level': self.confidence_level,
            'lead_time_days': self.lead_time_days,
            'safety_stock_percentage': self.safety_stock_percentage,
            'service_level': self.service_level,
            'algorithm_params': {
                'alpha': self.alpha,
                'beta': self.beta,
                'gamma': self.gamma,
                'window_size': self.window_size,
            }
        }
    
    @api.model
    def _create_default_parameters(self):
        """Create default parameter sets"""
        default_params = [
            {
                'name': 'Conservative',
                'code': 'CONSERVATIVE',
                'description': 'Conservative forecasting with high safety stock',
                'confidence_level': 95.0,
                'safety_stock_percentage': 30.0,
                'service_level': 98.0,
                'alpha': 0.2,
                'is_default': True,
            },
            {
                'name': 'Balanced',
                'code': 'BALANCED',
                'description': 'Balanced approach with moderate parameters',
                'confidence_level': 90.0,
                'safety_stock_percentage': 20.0,
                'service_level': 95.0,
                'alpha': 0.3,
            },
            {
                'name': 'Aggressive',
                'code': 'AGGRESSIVE',
                'description': 'Aggressive forecasting with low safety stock',
                'confidence_level': 85.0,
                'safety_stock_percentage': 10.0,
                'service_level': 90.0,
                'alpha': 0.4,
            },
        ]
        
        for param_data in default_params:
            if not self.search([('code', '=', param_data['code'])]):
                self.create(param_data)
    
    @api.model
    def create(self, vals):
        """Override create to ensure only one default parameter set"""
        if vals.get('is_default'):
            # Unset other default parameter sets
            self.search([('is_default', '=', True)]).write({'is_default': False})
        return super(ForecastParameter, self).create(vals)
    
    def write(self, vals):
        """Override write to ensure only one default parameter set"""
        if vals.get('is_default'):
            # Unset other default parameter sets
            self.search([('is_default', '=', True), ('id', 'not in', self.ids)]).write({'is_default': False})
        return super(ForecastParameter, self).write(vals)
    
    def name_get(self):
        """Custom name display for forecast parameters"""
        result = []
        for record in self:
            name = f"{record.name}"
            if record.is_default:
                name += " (Default)"
            result.append((record.id, name))
        return result
    
    def copy(self, default=None):
        """Override copy to avoid duplicate codes"""
        default = default or {}
        default.update({
            'code': f"{self.code}_COPY",
            'name': f"{self.name} (Copy)",
            'is_default': False,
        })
        return super(ForecastParameter, self).copy(default)
