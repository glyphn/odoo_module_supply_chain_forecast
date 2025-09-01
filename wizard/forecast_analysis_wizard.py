# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
import logging

_logger = logging.getLogger(__name__)

class ForecastAnalysisWizard(models.TransientModel):
    """
    Wizard for analyzing forecast performance and accuracy
    """
    _name = 'forecast.analysis.wizard'
    _description = 'Forecast Analysis Wizard'

    # Analysis Parameters
    product_ids = fields.Many2many('product.product', string='Products')
    location_ids = fields.Many2many('stock.location', string='Locations')
    forecast_method_ids = fields.Many2many('forecast.method', string='Forecast Methods')
    
    # Date Range
    date_from = fields.Date('Date From', required=True)
    date_to = fields.Date('Date To', required=True)
    
    # Analysis Type
    analysis_type = fields.Selection([
        ('accuracy', 'Forecast Accuracy'),
        ('performance', 'Performance Comparison'),
        ('trends', 'Trend Analysis'),
        ('outliers', 'Outlier Detection')
    ], string='Analysis Type', required=True, default='accuracy')
    
    # Metrics
    include_mape = fields.Boolean('Include MAPE', default=True)
    include_mae = fields.Boolean('Include MAE', default=True)
    include_rmse = fields.Boolean('Include RMSE', default=True)
    include_bias = fields.Boolean('Include Bias', default=True)
    
    # Output Options
    generate_report = fields.Boolean('Generate Report', default=True)
    export_to_excel = fields.Boolean('Export to Excel', default=False)
    send_email = fields.Boolean('Send Email Report', default=False)
    email_recipients = fields.Many2many('res.users', string='Email Recipients')
    
    # Results
    analysis_results = fields.Text('Analysis Results', readonly=True)
    report_url = fields.Char('Report URL', readonly=True)
    
    @api.constrains('date_from', 'date_to')
    def _check_date_range(self):
        """Validate date range"""
        for record in self:
            if record.date_from and record.date_to:
                if record.date_from >= record.date_to:
                    raise ValidationError(_('End date must be after start date.'))
    
    def action_run_analysis(self):
        """Run the forecast analysis"""
        self.ensure_one()
        
        # Validate inputs
        if not self.product_ids and not self.location_ids:
            raise UserError(_('Please select at least products or locations for analysis.'))
        
        # Build domain for analysis
        domain = [
            ('state', '=', 'completed'),
            ('forecast_date', '>=', self.date_from),
            ('forecast_date', '<=', self.date_to)
        ]
        
        if self.product_ids:
            domain.append(('product_id', 'in', self.product_ids.ids))
        
        if self.location_ids:
            domain.append(('location_id', 'in', self.location_ids.ids))
        
        if self.forecast_method_ids:
            domain.append(('method_used', 'in', self.forecast_method_ids.mapped('name')))
        
        # Get accuracy records
        accuracy_records = self.env['forecast.accuracy'].search(domain)
        
        if not accuracy_records:
            raise UserError(_('No accuracy records found for the selected criteria.'))
        
        # Run analysis based on type
        if self.analysis_type == 'accuracy':
            results = self._analyze_accuracy(accuracy_records)
        elif self.analysis_type == 'performance':
            results = self._analyze_performance(accuracy_records)
        elif self.analysis_type == 'trends':
            results = self._analyze_trends(accuracy_records)
        elif self.analysis_type == 'outliers':
            results = self._analyze_outliers(accuracy_records)
        else:
            raise UserError(_('Invalid analysis type.'))
        
        # Update wizard with results
        self.write({
            'analysis_results': results
        })
        
        # Generate report if requested
        if self.generate_report:
            report_url = self._generate_report(accuracy_records, results)
            self.write({'report_url': report_url})
        
        # Export to Excel if requested
        if self.export_to_excel:
            self._export_to_excel(accuracy_records)
        
        # Send email if requested
        if self.send_email and self.email_recipients:
            self._send_email_report(results)
        
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'forecast.analysis.wizard',
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
            'context': {'show_results': True}
        }
    
    def _analyze_accuracy(self, accuracy_records):
        """Analyze forecast accuracy"""
        results = "=== FORECAST ACCURACY ANALYSIS ===\n\n"
        
        # Overall statistics
        total_records = len(accuracy_records)
        avg_accuracy = sum(accuracy_records.mapped('accuracy_percentage')) / total_records
        
        results += f"Total Records Analyzed: {total_records}\n"
        results += f"Average Accuracy: {avg_accuracy:.2f}%\n\n"
        
        # Accuracy distribution
        high_accuracy = accuracy_records.filtered(lambda r: r.accuracy_percentage >= 90)
        good_accuracy = accuracy_records.filtered(lambda r: 80 <= r.accuracy_percentage < 90)
        fair_accuracy = accuracy_records.filtered(lambda r: 70 <= r.accuracy_percentage < 80)
        poor_accuracy = accuracy_records.filtered(lambda r: r.accuracy_percentage < 70)
        
        results += "Accuracy Distribution:\n"
        results += f"  Excellent (≥90%): {len(high_accuracy)} ({len(high_accuracy)/total_records*100:.1f}%)\n"
        results += f"  Good (80-90%): {len(good_accuracy)} ({len(good_accuracy)/total_records*100:.1f}%)\n"
        results += f"  Fair (70-80%): {len(fair_accuracy)} ({len(fair_accuracy)/total_records*100:.1f}%)\n"
        results += f"  Poor (<70%): {len(poor_accuracy)} ({len(poor_accuracy)/total_records*100:.1f}%)\n\n"
        
        # Method comparison
        results += "Accuracy by Method:\n"
        for method in accuracy_records.mapped('method_used'):
            method_records = accuracy_records.filtered(lambda r: r.method_used == method)
            if method_records:
                method_avg = sum(method_records.mapped('accuracy_percentage')) / len(method_records)
                results += f"  {method}: {method_avg:.2f}% ({len(method_records)} records)\n"
        
        return results
    
    def _analyze_performance(self, accuracy_records):
        """Analyze forecast performance metrics"""
        results = "=== FORECAST PERFORMANCE ANALYSIS ===\n\n"
        
        # Calculate metrics
        if self.include_mape:
            mape = self._calculate_mape(accuracy_records)
            results += f"Mean Absolute Percentage Error (MAPE): {mape:.2f}%\n"
        
        if self.include_mae:
            mae = self._calculate_mae(accuracy_records)
            results += f"Mean Absolute Error (MAE): {mae:.2f}\n"
        
        if self.include_rmse:
            rmse = self._calculate_rmse(accuracy_records)
            results += f"Root Mean Square Error (RMSE): {rmse:.2f}\n"
        
        if self.include_bias:
            bias = self._calculate_bias(accuracy_records)
            results += f"Forecast Bias: {bias:.2f}\n"
        
        results += "\n"
        
        # Performance by product
        results += "Performance by Product:\n"
        for product in accuracy_records.mapped('product_id'):
            product_records = accuracy_records.filtered(lambda r: r.product_id == product)
            if product_records:
                avg_accuracy = sum(product_records.mapped('accuracy_percentage')) / len(product_records)
                results += f"  {product.name}: {avg_accuracy:.2f}%\n"
        
        return results
    
    def _analyze_trends(self, accuracy_records):
        """Analyze forecast accuracy trends over time"""
        results = "=== FORECAST TREND ANALYSIS ===\n\n"
        
        # Group by month
        monthly_data = {}
        for record in accuracy_records:
            month_key = record.forecast_date.strftime('%Y-%m')
            if month_key not in monthly_data:
                monthly_data[month_key] = []
            monthly_data[month_key].append(record.accuracy_percentage)
        
        results += "Monthly Accuracy Trends:\n"
        for month in sorted(monthly_data.keys()):
            avg_accuracy = sum(monthly_data[month]) / len(monthly_data[month])
            results += f"  {month}: {avg_accuracy:.2f}% ({len(monthly_data[month])} forecasts)\n"
        
        # Trend direction
        if len(monthly_data) >= 2:
            months = sorted(monthly_data.keys())
            first_month_avg = sum(monthly_data[months[0]]) / len(monthly_data[months[0]])
            last_month_avg = sum(monthly_data[months[-1]]) / len(monthly_data[months[-1]])
            
            if last_month_avg > first_month_avg:
                trend = "Improving"
            elif last_month_avg < first_month_avg:
                trend = "Declining"
            else:
                trend = "Stable"
            
            results += f"\nOverall Trend: {trend}\n"
        
        return results
    
    def _analyze_outliers(self, accuracy_records):
        """Detect and analyze forecast outliers"""
        results = "=== OUTLIER DETECTION ANALYSIS ===\n\n"
        
        # Calculate statistics for outlier detection
        accuracies = accuracy_records.mapped('accuracy_percentage')
        mean_accuracy = sum(accuracies) / len(accuracies)
        
        # Calculate standard deviation
        variance = sum((x - mean_accuracy) ** 2 for x in accuracies) / len(accuracies)
        std_dev = variance ** 0.5
        
        # Define outliers (beyond 2 standard deviations)
        outliers = accuracy_records.filtered(
            lambda r: abs(r.accuracy_percentage - mean_accuracy) > 2 * std_dev
        )
        
        results += f"Total Records: {len(accuracy_records)}\n"
        results += f"Mean Accuracy: {mean_accuracy:.2f}%\n"
        results += f"Standard Deviation: {std_dev:.2f}%\n"
        results += f"Outliers Detected: {len(outliers)} ({len(outliers)/len(accuracy_records)*100:.1f}%)\n\n"
        
        if outliers:
            results += "Outlier Details:\n"
            for outlier in outliers[:10]:  # Show first 10 outliers
                results += f"  {outlier.product_id.name} - {outlier.accuracy_percentage:.2f}% ({outlier.forecast_date})\n"
        
        return results
    
    def _calculate_mape(self, accuracy_records):
        """Calculate Mean Absolute Percentage Error"""
        records_with_actual = accuracy_records.filtered(lambda r: r.actual_quantity > 0)
        if not records_with_actual:
            return 0.0
        
        mape_values = []
        for record in records_with_actual:
            mape = abs((record.actual_quantity - record.forecasted_quantity) / record.actual_quantity) * 100
            mape_values.append(mape)
        
        return sum(mape_values) / len(mape_values)
    
    def _calculate_mae(self, accuracy_records):
        """Calculate Mean Absolute Error"""
        mae_values = accuracy_records.mapped('absolute_error')
        return sum(mae_values) / len(mae_values) if mae_values else 0.0
    
    def _calculate_rmse(self, accuracy_records):
        """Calculate Root Mean Square Error"""
        squared_errors = [(r.actual_quantity - r.forecasted_quantity) ** 2 for r in accuracy_records]
        mse = sum(squared_errors) / len(squared_errors) if squared_errors else 0.0
        return mse ** 0.5
    
    def _calculate_bias(self, accuracy_records):
        """Calculate forecast bias"""
        errors = [r.actual_quantity - r.forecasted_quantity for r in accuracy_records]
        return sum(errors) / len(errors) if errors else 0.0
    
    def _generate_report(self, accuracy_records, results):
        """Generate a detailed report"""
        # This would typically generate a PDF or HTML report
        # For now, we'll just return a placeholder URL
        return f"/forecast/analysis/report/{self.id}"
    
    def _export_to_excel(self, accuracy_records):
        """Export analysis results to Excel"""
        # This would typically use a library like xlsxwriter
        # For now, we'll just log the action
        _logger.info(f"Exporting {len(accuracy_records)} records to Excel")
    
    def _send_email_report(self, results):
        """Send email report to recipients"""
        try:
            for user in self.email_recipients:
                self.env['mail.message'].create({
                    'model': 'res.users',
                    'res_id': user.id,
                    'message_type': 'email',
                    'subject': f'Forecast Analysis Report - {self.analysis_type.title()}',
                    'body': f"""
                    Forecast Analysis Report
                    
                    Analysis Type: {self.analysis_type}
                    Date Range: {self.date_from} to {self.date_to}
                    
                    Results:
                    {results}
                    
                    Generated by: {self.env.user.name}
                    """,
                    'author_id': self.env.user.partner_id.id,
                })
        except Exception as e:
            _logger.error(f"Error sending email report: {str(e)}")
    
    def action_view_accuracy_records(self):
        """View the accuracy records used in analysis"""
        self.ensure_one()
        
        domain = [
            ('state', '=', 'completed'),
            ('forecast_date', '>=', self.date_from),
            ('forecast_date', '<=', self.date_to)
        ]
        
        if self.product_ids:
            domain.append(('product_id', 'in', self.product_ids.ids))
        
        if self.location_ids:
            domain.append(('location_id', 'in', self.location_ids.ids))
        
        return {
            'type': 'ir.actions.act_window',
            'name': _('Accuracy Records'),
            'res_model': 'forecast.accuracy',
            'view_mode': 'tree,form',
            'domain': domain,
        }
    
    def action_close(self):
        """Close the wizard"""
        return {'type': 'ir.actions.act_window_close'}
