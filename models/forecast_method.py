# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
import logging
import math
import statistics
from collections import deque

_logger = logging.getLogger(__name__)

class ForecastMethod(models.Model):
    """
    Forecast method model that implements different forecasting algorithms
    for demand prediction and inventory optimization.
    """
    _name = 'forecast.method'
    _description = 'Forecast Method'
    _order = 'sequence, name'

    # Basic Information
    name = fields.Char('Method Name', required=True)
    code = fields.Char('Method Code', required=True, unique=True)
    description = fields.Text('Description')
    sequence = fields.Integer('Sequence', default=10)
    
    # Method Configuration
    method_type = fields.Selection([
        ('moving_average', 'Moving Average'),
        ('exponential_smoothing', 'Exponential Smoothing'),
        ('arima', 'ARIMA'),
        ('seasonal_decomposition', 'Seasonal Decomposition'),
        ('regression', 'Linear Regression'),
        ('custom', 'Custom Algorithm')
    ], string='Method Type', required=True)
    
    # Algorithm Parameters
    window_size = fields.Integer('Window Size (Periods)', default=3, 
                               help='Number of periods for moving average calculation')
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
    
    # Status and Configuration
    active = fields.Boolean('Active', default=True)
    is_default = fields.Boolean('Default Method', default=False)
    
    # Performance Metrics
    accuracy_threshold = fields.Float('Accuracy Threshold (%)', default=80.0,
                                    help='Minimum accuracy threshold for this method')
    confidence_level = fields.Float('Default Confidence Level (%)', default=95.0)
    
    # Documentation
    formula = fields.Text('Mathematical Formula')
    usage_notes = fields.Text('Usage Notes')
    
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
    
    @api.constrains('window_size')
    def _check_window_size(self):
        """Validate window size is positive"""
        for record in self:
            if record.window_size <= 0:
                raise ValidationError(_('Window size must be greater than 0'))
    
    def _generate_forecast(self, historical_data, parameters=None):
        """
        Generate forecast using the selected method
        
        Args:
            historical_data (dict): Historical demand data by period
            parameters (forecast.parameter): Optional parameter overrides
            
        Returns:
            dict: Forecast result with quantity, confidence, and metadata
        """
        self.ensure_one()
        
        try:
            # Convert historical data to sorted list
            data_points = sorted(historical_data.items())
            values = [point[1] for point in data_points]
            
            if not values:
                raise UserError(_('No historical data available for forecasting'))
            
            # Apply parameter overrides if provided
            method_params = self._get_method_parameters(parameters)
            
            # Generate forecast based on method type
            if self.method_type == 'moving_average':
                result = self._moving_average_forecast(values, method_params)
            elif self.method_type == 'exponential_smoothing':
                result = self._exponential_smoothing_forecast(values, method_params)
            elif self.method_type == 'arima':
                result = self._arima_forecast(values, method_params)
            elif self.method_type == 'seasonal_decomposition':
                result = self._seasonal_decomposition_forecast(values, method_params)
            elif self.method_type == 'regression':
                result = self._regression_forecast(values, method_params)
            else:
                raise UserError(_('Unsupported forecast method: %s') % self.method_type)
            
            # Add metadata to result
            result.update({
                'method_name': self.name,
                'method_code': self.code,
                'historical_periods': len(values),
                'data_points': data_points
            })
            
            return result
            
        except Exception as e:
            _logger.error(f"Error in forecast generation for method {self.name}: {str(e)}")
            raise UserError(_('Error generating forecast: %s') % str(e))
    
    def _get_method_parameters(self, parameters=None):
        """Get method parameters with optional overrides"""
        params = {
            'window_size': self.window_size,
            'alpha': self.alpha,
            'beta': self.beta,
            'gamma': self.gamma,
            'p_order': self.p_order,
            'd_order': self.d_order,
            'q_order': self.q_order,
            'seasonal_period': self.seasonal_period,
        }
        
        # Apply parameter overrides if provided
        if parameters:
            if parameters.window_size:
                params['window_size'] = parameters.window_size
            if parameters.alpha:
                params['alpha'] = parameters.alpha
            if parameters.beta:
                params['beta'] = parameters.beta
            if parameters.gamma:
                params['gamma'] = parameters.gamma
        
        return params
    
    def _moving_average_forecast(self, values, params):
        """Simple moving average forecast"""
        window_size = params['window_size']
        
        if len(values) < window_size:
            # If not enough data, use average of available data
            forecast_value = sum(values) / len(values)
        else:
            # Calculate moving average
            recent_values = values[-window_size:]
            forecast_value = sum(recent_values) / window_size
        
        # Calculate confidence based on data variability
        confidence = self._calculate_confidence(values, forecast_value)
        
        return {
            'forecasted_quantity': forecast_value,
            'confidence_level': confidence,
            'method_details': f'Moving Average (window={window_size})'
        }
    
    def _exponential_smoothing_forecast(self, values, params):
        """Exponential smoothing forecast"""
        alpha = params['alpha']
        beta = params['beta']
        gamma = params['gamma']
        
        if len(values) < 2:
            forecast_value = values[0] if values else 0
        else:
            # Simple exponential smoothing
            if len(values) >= 3:
                # Double exponential smoothing (Holt's method)
                forecast_value = self._double_exponential_smoothing(values, alpha, beta)
            else:
                # Simple exponential smoothing
                forecast_value = self._simple_exponential_smoothing(values, alpha)
        
        # Calculate confidence
        confidence = self._calculate_confidence(values, forecast_value)
        
        return {
            'forecasted_quantity': forecast_value,
            'confidence_level': confidence,
            'method_details': f'Exponential Smoothing (α={alpha}, β={beta})'
        }
    
    def _simple_exponential_smoothing(self, values, alpha):
        """Simple exponential smoothing implementation"""
        if not values:
            return 0
        
        # Initialize with first value
        smoothed = values[0]
        
        # Apply exponential smoothing
        for value in values[1:]:
            smoothed = alpha * value + (1 - alpha) * smoothed
        
        return smoothed
    
    def _double_exponential_smoothing(self, values, alpha, beta):
        """Double exponential smoothing (Holt's method) for trend"""
        if len(values) < 2:
            return values[0] if values else 0
        
        # Initialize level and trend
        level = values[0]
        trend = values[1] - values[0] if len(values) > 1 else 0
        
        # Apply double exponential smoothing
        for value in values[1:]:
            prev_level = level
            level = alpha * value + (1 - alpha) * (level + trend)
            trend = beta * (level - prev_level) + (1 - beta) * trend
        
        # Forecast for next period
        return level + trend
    
    def _arima_forecast(self, values, params):
        """ARIMA forecast implementation (simplified)"""
        try:
            # Try to import statsmodels for ARIMA
            try:
                from statsmodels.tsa.arima.model import ARIMA
                from statsmodels.tsa.stattools import adfuller
                
                # Check if data is stationary
                adf_result = adfuller(values)
                is_stationary = adf_result[1] < 0.05
                
                if not is_stationary:
                    # Apply differencing to make stationary
                    diff_values = [values[i] - values[i-1] for i in range(1, len(values))]
                    values = diff_values
                
                # Fit ARIMA model
                p, d, q = params['p_order'], params['d_order'], params['q_order']
                model = ARIMA(values, order=(p, d, q))
                fitted_model = model.fit()
                
                # Generate forecast
                forecast = fitted_model.forecast(steps=1)
                forecast_value = forecast[0]
                
                # Calculate confidence interval
                conf_int = fitted_model.get_forecast(steps=1).conf_int()
                confidence = 95.0  # ARIMA typically provides 95% confidence
                
            except ImportError:
                # Fallback to simple moving average if statsmodels not available
                _logger.warning("statsmodels not available, using fallback method")
                forecast_value = sum(values[-3:]) / 3  # Simple 3-period average
                confidence = 80.0
            
            return {
                'forecasted_quantity': forecast_value,
                'confidence_level': confidence,
                'method_details': f'ARIMA({p},{d},{q})'
            }
            
        except Exception as e:
            _logger.error(f"ARIMA forecast error: {str(e)}")
            # Fallback to simple average
            forecast_value = sum(values) / len(values)
            return {
                'forecasted_quantity': forecast_value,
                'confidence_level': 70.0,
                'method_details': 'ARIMA (fallback to average)'
            }
    
    def _seasonal_decomposition_forecast(self, values, params):
        """Seasonal decomposition forecast"""
        seasonal_period = params['seasonal_period']
        
        if len(values) < seasonal_period * 2:
            # Not enough data for seasonal decomposition, use simple average
            forecast_value = sum(values) / len(values)
            confidence = 70.0
        else:
            # Simple seasonal adjustment
            forecast_value = self._simple_seasonal_forecast(values, seasonal_period)
            confidence = 85.0
        
        return {
            'forecasted_quantity': forecast_value,
            'confidence_level': confidence,
            'method_details': f'Seasonal Decomposition (period={seasonal_period})'
        }
    
    def _simple_seasonal_forecast(self, values, seasonal_period):
        """Simple seasonal forecasting using seasonal averages"""
        if len(values) < seasonal_period:
            return sum(values) / len(values)
        
        # Calculate seasonal averages
        seasonal_averages = []
        for i in range(seasonal_period):
            seasonal_values = [values[j] for j in range(i, len(values), seasonal_period)]
            if seasonal_values:
                seasonal_averages.append(sum(seasonal_values) / len(seasonal_values))
            else:
                seasonal_averages.append(0)
        
        # Use the seasonal average for the next period
        next_period = len(values) % seasonal_period
        return seasonal_averages[next_period]
    
    def _regression_forecast(self, values, params):
        """Linear regression forecast"""
        if len(values) < 2:
            return values[0] if values else 0
        
        # Simple linear regression
        n = len(values)
        x_values = list(range(n))
        
        # Calculate regression coefficients
        sum_x = sum(x_values)
        sum_y = sum(values)
        sum_xy = sum(x * y for x, y in zip(x_values, values))
        sum_x2 = sum(x * x for x in x_values)
        
        # Calculate slope and intercept
        slope = (n * sum_xy - sum_x * sum_y) / (n * sum_x2 - sum_x * sum_x)
        intercept = (sum_y - slope * sum_x) / n
        
        # Forecast for next period
        forecast_value = slope * n + intercept
        
        # Ensure non-negative forecast
        forecast_value = max(0, forecast_value)
        
        # Calculate confidence based on R-squared
        confidence = self._calculate_regression_confidence(values, x_values, slope, intercept)
        
        return {
            'forecasted_quantity': forecast_value,
            'confidence_level': confidence,
            'method_details': f'Linear Regression (slope={slope:.3f})'
        }
    
    def _calculate_regression_confidence(self, values, x_values, slope, intercept):
        """Calculate confidence level for regression forecast"""
        if len(values) < 3:
            return 70.0
        
        # Calculate R-squared
        y_mean = sum(values) / len(values)
        ss_tot = sum((y - y_mean) ** 2 for y in values)
        ss_res = sum((y - (slope * x + intercept)) ** 2 for x, y in zip(x_values, values))
        
        if ss_tot == 0:
            return 100.0
        
        r_squared = 1 - (ss_res / ss_tot)
        
        # Convert R-squared to confidence level (0-100)
        confidence = min(95.0, max(50.0, r_squared * 100))
        
        return confidence
    
    def _calculate_confidence(self, values, forecast_value):
        """Calculate confidence level based on data variability"""
        if len(values) < 2:
            return 70.0
        
        # Calculate coefficient of variation
        mean_value = sum(values) / len(values)
        if mean_value == 0:
            return 70.0
        
        variance = sum((x - mean_value) ** 2 for x in values) / len(values)
        std_dev = math.sqrt(variance)
        cv = std_dev / mean_value
        
        # Convert CV to confidence level (inverse relationship)
        # Lower CV = higher confidence
        confidence = max(50.0, min(95.0, 95.0 - (cv * 50)))
        
        return confidence
    
    @api.model
    def create(self, vals):
        """Override create to ensure only one default method"""
        if vals.get('is_default'):
            # Unset other default methods
            self.search([('is_default', '=', True)]).write({'is_default': False})
        return super(ForecastMethod, self).create(vals)
    
    def write(self, vals):
        """Override write to ensure only one default method"""
        if vals.get('is_default'):
            # Unset other default methods
            self.search([('is_default', '=', True), ('id', 'not in', self.ids)]).write({'is_default': False})
        return super(ForecastMethod, self).write(vals)
    
    def name_get(self):
        """Custom name display for forecast methods"""
        result = []
        for record in self:
            name = f"{record.name} ({record.method_type})"
            result.append((record.id, name))
        return result
