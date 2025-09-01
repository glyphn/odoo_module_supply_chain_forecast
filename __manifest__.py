{
    'name': 'Supply Chain & Inventory Forecasting',
    'version': '1.0.0',
    'category': 'Inventory/Supply Chain',
    'summary': 'Advanced demand forecasting and inventory optimization for supply chain management',
    'description': """
        Comprehensive supply chain forecasting module for Odoo that provides:
        
        * Advanced demand forecasting using multiple algorithms (Moving Average, Exponential Smoothing, ARIMA)
        * Automated inventory optimization and reorder point calculation
        * Procurement proposal generation and approval workflows
        * Real-time forecasting dashboards and KPIs
        * Integration with stock, purchase, and sales modules
        * Multi-warehouse support and transfer order management
        * Seasonal analysis and trend detection
        * Automated alerts and notifications
        * Role-based access control and security
        
        This module transforms reactive inventory management into proactive, 
        data-driven supply chain optimization.
    """,
    'author': 'Supply Chain Solutions',
    'website': 'https://www.supplychainforecast.com',
    'license': 'LGPL-3',
    'depends': [
        'base',
        'stock',
        'purchase',
        'sale_management',
        'product',
        'mail',
        'web',
    ],
    'data': [
        # Security
        'security/supply_chain_forecast_security.xml',
        'security/ir.model.access.csv',
        
        # Data
        'data/forecast_methods_data.xml',
        'data/forecast_parameters_data.xml',
        'data/demo_data.xml',
        
        # Views
        'views/forecast_plan_views.xml',
        'views/forecast_method_views.xml',
        'views/forecast_parameter_views.xml',
        'views/forecast_accuracy_views.xml',
        'views/forecast_simulation_views.xml',
        'views/replenishment_proposal_views.xml',
        'views/forecast_dashboard_views.xml',
        'views/product_forecast_views.xml',
        'views/menu_views.xml',
        
        # Wizards
        'wizard/forecast_generation_wizard_views.xml',
        'wizard/forecast_analysis_wizard_views.xml',
        
        # Reports
        'report/forecast_report_templates.xml',
        'report/forecast_reports.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'supply_chain_forecast/static/src/js/forecast_dashboard.js',
            'supply_chain_forecast/static/src/js/forecast_charts.js',
            'supply_chain_forecast/static/src/css/forecast_dashboard.css',
        ],
        'web.assets_qweb': [
            'supply_chain_forecast/static/src/xml/forecast_dashboard.xml',
        ],
    },
    'demo': [
        'data/demo_data.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
    'sequence': 1,
    'price': 0.0,
    'currency': 'EUR',

    'post_init_hook': 'post_init_hook',
    'uninstall_hook': 'uninstall_hook',
}
