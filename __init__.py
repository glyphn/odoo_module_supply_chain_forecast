# -*- coding: utf-8 -*-
"""
Supply Chain & Inventory Forecasting Module

This module provides advanced demand forecasting and inventory optimization
capabilities for Odoo ERP systems.
"""

from . import models
from . import wizard
from . import report

def post_init_hook(cr, registry):
    """
    Post-installation hook to set up initial data and configurations
    """
    from odoo import api, SUPERUSER_ID
    
    env = api.Environment(cr, SUPERUSER_ID, {})
    
    # Create default forecast parameters
    env['forecast.parameter']._create_default_parameters()
    
    # Set up demo data if in demo mode
    if env['ir.module.module'].search([('name', '=', 'supply_chain_forecast')]).demo:
        env['forecast.plan']._create_demo_forecasts()

def uninstall_hook(cr, registry):
    """
    Uninstallation hook to clean up data
    """
    from odoo import api, SUPERUSER_ID
    
    env = api.Environment(cr, SUPERUSER_ID, {})
    
    # Clean up any custom data if needed
    # This is optional and depends on business requirements
    pass
