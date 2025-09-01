# Supply Chain & Inventory Forecasting Module for Odoo

## Overview

The Supply Chain & Inventory Forecasting module is a comprehensive solution for advanced demand forecasting and inventory optimization within Odoo ERP systems. This module extends Odoo's capabilities by introducing sophisticated forecasting algorithms, automated procurement suggestions, and intuitive dashboards for supply chain management.

## Features

### 🎯 Core Forecasting Capabilities
- **Multiple Forecasting Methods**: Moving Average, Exponential Smoothing, ARIMA, Seasonal Decomposition, Linear Regression
- **Historical Data Analysis**: Automatic extraction from sales orders, stock movements, and inventory levels
- **Forecast Accuracy Tracking**: MAPE, RMSE, MAE metrics with continuous improvement
- **What-if Scenarios**: Simulation capabilities to compare different forecasting approaches

### 📊 Advanced Dashboard & Analytics
- **Real-time KPI Monitoring**: Forecast accuracy, inventory turnover, service level, fill rate
- **Interactive Charts**: Trend analysis, accuracy metrics, inventory distribution
- **Drill-down Capabilities**: From aggregate views to SKU-level details
- **Export Functionality**: PDF reports and Excel exports

### 🔄 Automated Procurement
- **Smart Replenishment Proposals**: Purchase Orders, Manufacturing Orders, Transfer Orders
- **Approval Workflows**: Manager review and approval processes
- **Lead Time Optimization**: Supplier-specific lead time management
- **Safety Stock Calculations**: Dynamic safety stock based on demand variability

### ⚙️ Configuration & Customization
- **Flexible Parameters**: Configurable forecasting horizons, safety stock levels, reorder points
- **Product-specific Settings**: Individual forecasting methods per product
- **Location Management**: Multi-warehouse forecasting and replenishment
- **User Role Management**: Admin, Manager, Analyst, and User permissions

## Installation

### Prerequisites
- Odoo 16.0 or later
- Python 3.8+ with the following packages:
  - numpy
  - pandas
  - scipy
  - statsmodels (optional, for advanced forecasting)

### Installation Steps

1. **Clone or download the module** to your Odoo addons directory:
   ```bash
   cd /path/to/odoo/addons
   git clone <repository-url> supply_chain_forecast
   ```

2. **Install Python dependencies** (if not already installed):
   ```bash
   pip install numpy pandas scipy statsmodels
   ```

3. **Update Odoo addons list**:
   - Go to Apps → Update Apps List
   - Or restart Odoo server

4. **Install the module**:
   - Go to Apps → Search for "Supply Chain Forecast"
   - Click Install

5. **Configure initial settings**:
   - Go to Supply Chain Forecast → Configuration → Forecast Parameters
   - Set up default forecasting methods and parameters

## Configuration

### Initial Setup

1. **Forecast Methods Configuration**:
   - Navigate to Supply Chain Forecast → Configuration → Forecast Methods
   - Review and adjust default forecasting algorithms
   - Configure method-specific parameters

2. **Forecast Parameters**:
   - Go to Supply Chain Forecast → Configuration → Forecast Parameters
   - Create parameter sets for different business scenarios
   - Define conservative, balanced, and aggressive strategies

3. **Product Configuration**:
   - Open any product form
   - Go to the "Forecasting" tab
   - Enable forecasting for the product
   - Set default method and parameters
   - Configure inventory optimization settings

### User Groups and Permissions

The module creates four user groups:

- **Supply Chain Forecast Admin**: Full access to all features and configuration
- **Supply Chain Forecast Manager**: Can approve proposals and adjust forecasts
- **Supply Chain Forecast Analyst**: Can view forecasts and run simulations
- **Supply Chain Forecast User**: Basic access to view forecasts and proposals

## Usage

### Generating Forecasts

1. **Bulk Forecast Generation**:
   - Go to Supply Chain Forecast → Forecasting → Generate Forecasts
   - Select products, categories, or locations
   - Choose forecasting method and parameters
   - Set date range and horizon
   - Click "Generate Forecasts"

2. **Individual Product Forecasting**:
   - Open a product form
   - Go to the "Forecasting" tab
   - Click "Generate Forecast"
   - Review and adjust parameters as needed

### Dashboard Overview

1. **Access the Dashboard**:
   - Go to Supply Chain Forecast → Dashboard
   - View real-time KPIs and metrics
   - Analyze trends and patterns

2. **KPI Cards**:
   - Click on any KPI card to drill down to detailed views
   - Monitor forecast accuracy, inventory turnover, and service levels
   - Track pending replenishment proposals

3. **Charts and Analytics**:
   - Interactive charts for trend analysis
   - Export charts as images
   - Filter data by date range, category, or location

### Managing Replenishment Proposals

1. **Review Proposals**:
   - Go to Supply Chain Forecast → Replenishment → Proposals
   - View all generated proposals
   - Filter by status, type, or priority

2. **Approval Process**:
   - Review proposal details and recommendations
   - Approve, reject, or modify proposals
   - Add comments and notes

3. **Creating Orders**:
   - Approved proposals can be converted to actual orders
   - Automatic creation of Purchase Orders, Manufacturing Orders, or Transfer Orders
   - Integration with existing Odoo workflows

### Forecast Analysis

1. **Accuracy Analysis**:
   - Go to Supply Chain Forecast → Analysis → Forecast Accuracy
   - Compare forecasted vs actual demand
   - Identify trends in forecast accuracy
   - Generate improvement recommendations

2. **Simulation Scenarios**:
   - Create what-if scenarios
   - Compare different forecasting methods
   - Analyze impact of parameter changes
   - Export simulation results

## API Reference

### Models

#### forecast.plan
Main model for storing forecast results.

**Key Fields:**
- `product_id`: Related product
- `location_id`: Warehouse/location
- `forecast_date`: Date of forecast
- `forecast_quantity`: Predicted demand
- `method_id`: Forecasting method used
- `accuracy`: Forecast accuracy percentage
- `state`: Forecast status (draft, validated, approved, cancelled)

**Key Methods:**
- `generate_forecast()`: Generate forecast using specified method
- `validate_forecast()`: Validate forecast results
- `create_replenishment_proposals()`: Generate procurement suggestions

#### forecast.method
Defines available forecasting algorithms.

**Key Fields:**
- `name`: Method name
- `code`: Internal code identifier
- `description`: Method description
- `parameters`: JSON field for method-specific parameters
- `is_active`: Whether method is available for use

#### replenishment.proposal
Stores procurement suggestions.

**Key Fields:**
- `product_id`: Product to replenish
- `quantity`: Suggested quantity
- `proposal_type`: Purchase, Manufacturing, or Transfer
- `priority`: High, Medium, or Low
- `state`: Draft, Pending, Approved, Rejected, or Cancelled

### Wizards

#### forecast.generation.wizard
Bulk forecast generation wizard.

**Features:**
- Product/category selection
- Method and parameter configuration
- Date range specification
- Batch processing with progress tracking

#### forecast.analysis.wizard
Forecast analysis and reporting wizard.

**Features:**
- Multiple analysis types (accuracy, performance, trends)
- Report generation
- Excel export capabilities
- Email notifications

## Development

### Adding Custom Forecasting Methods

1. **Extend the forecast.method model**:
   ```python
   class CustomForecastMethod(models.Model):
       _inherit = 'forecast.method'
       
       def generate_forecast(self, historical_data, parameters):
           # Implement your custom forecasting logic
           pass
   ```

2. **Register the method**:
   ```python
   # In data/forecast_methods_data.xml
   <record id="custom_method" model="forecast.method">
       <field name="name">Custom Method</field>
       <field name="code">custom</field>
       <field name="description">Custom forecasting algorithm</field>
   </record>
   ```

### Customizing the Dashboard

1. **Add new KPI cards**:
   - Extend the dashboard template
   - Add corresponding JavaScript handlers
   - Implement backend data methods

2. **Custom charts**:
   - Create new chart widgets
   - Register them in the widget registry
   - Add to dashboard layout

### Testing

Run the test suite:
```bash
python -m pytest tests/ -v
```

Or use Odoo's test framework:
```bash
./odoo-bin -d test_db -i supply_chain_forecast --test-enable
```

## Troubleshooting

### Common Issues

1. **Forecast Generation Fails**:
   - Check if historical data is available
   - Verify forecasting method parameters
   - Ensure sufficient data points for selected method

2. **Dashboard Not Loading**:
   - Check browser console for JavaScript errors
   - Verify static assets are properly loaded
   - Clear browser cache

3. **Performance Issues**:
   - Optimize database queries
   - Use background jobs for heavy calculations
   - Consider data archiving for old records

### Debug Mode

Enable debug mode for detailed error messages:
```python
# In odoo.conf
[options]
log_level = debug
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Submit a pull request

## License

This module is licensed under LGPL-3.0.

## Support

For support and questions:
- Create an issue on GitHub
- Contact the development team
- Check the documentation wiki

## Changelog

### Version 1.0.0
- Initial release
- Basic forecasting methods (Moving Average, Exponential Smoothing)
- Dashboard with KPIs and charts
- Replenishment proposal system
- User role management

### Planned Features
- Machine learning-based forecasting
- Advanced seasonality detection
- IoT integration for real-time data
- Mobile app support
- Advanced reporting and BI integration

## Acknowledgments

- Odoo Community for the excellent framework
- Contributors and testers
- Open source forecasting libraries (statsmodels, scipy)

---

**Note**: This module is designed for Odoo 16.0+. For older versions, please check compatibility or contact support for migration assistance.
