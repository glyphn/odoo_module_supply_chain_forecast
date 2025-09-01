odoo.define('supply_chain_forecast.charts', function (require) {
    'use strict';

    var core = require('web.core');
    var Widget = require('web.Widget');
    var widgetRegistry = require('web.widget_registry');

    var QWeb = core.qweb;
    var _t = core._t;

    // Chart Utilities
    var ChartUtils = {
        // Color palette for charts
        colors: {
            primary: '#007bff',
            success: '#28a745',
            warning: '#ffc107',
            danger: '#dc3545',
            info: '#17a2b8',
            secondary: '#6c757d',
            light: '#f8f9fa',
            dark: '#343a40',
        },

        // Generate gradient colors
        generateGradient: function (color, alpha = 0.1) {
            return color.replace(')', `, ${alpha})`).replace('rgb', 'rgba');
        },

        // Format numbers for display
        formatNumber: function (value, decimals = 2) {
            if (typeof value !== 'number') return value;
            return value.toLocaleString(undefined, {
                minimumFractionDigits: decimals,
                maximumFractionDigits: decimals,
            });
        },

        // Format percentages
        formatPercentage: function (value, decimals = 1) {
            if (typeof value !== 'number') return value;
            return this.formatNumber(value, decimals) + '%';
        },

        // Calculate trend direction and color
        getTrendInfo: function (current, previous) {
            if (typeof current !== 'number' || typeof previous !== 'number') {
                return { direction: 'neutral', color: this.colors.secondary };
            }
            
            var change = current - previous;
            var percentage = previous !== 0 ? (change / previous) * 100 : 0;
            
            if (change > 0) {
                return { 
                    direction: 'up', 
                    color: this.colors.success,
                    percentage: percentage
                };
            } else if (change < 0) {
                return { 
                    direction: 'down', 
                    color: this.colors.danger,
                    percentage: Math.abs(percentage)
                };
            } else {
                return { 
                    direction: 'neutral', 
                    color: this.colors.secondary,
                    percentage: 0
                };
            }
        },

        // Default chart options
        getDefaultOptions: function (type = 'line') {
            var baseOptions = {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'top',
                        labels: {
                            usePointStyle: true,
                            padding: 20,
                            font: {
                                size: 12,
                            },
                        },
                    },
                    tooltip: {
                        backgroundColor: 'rgba(0, 0, 0, 0.8)',
                        titleColor: '#fff',
                        bodyColor: '#fff',
                        borderColor: '#fff',
                        borderWidth: 1,
                        cornerRadius: 6,
                        displayColors: true,
                        callbacks: {
                            label: function (context) {
                                var label = context.dataset.label || '';
                                if (label) {
                                    label += ': ';
                                }
                                if (context.parsed.y !== null) {
                                    label += ChartUtils.formatNumber(context.parsed.y);
                                }
                                return label;
                            },
                        },
                    },
                },
                elements: {
                    point: {
                        radius: 4,
                        hoverRadius: 6,
                    },
                    line: {
                        tension: 0.4,
                    },
                },
            };

            if (type === 'line' || type === 'bar') {
                baseOptions.scales = {
                    x: {
                        grid: {
                            display: false,
                        },
                        ticks: {
                            maxRotation: 45,
                        },
                    },
                    y: {
                        beginAtZero: true,
                        grid: {
                            color: 'rgba(0, 0, 0, 0.1)',
                        },
                    },
                };
            }

            return baseOptions;
        },
    };

    // Custom Chart Widgets
    var ForecastTrendChart = Widget.extend({
        template: 'forecast_trend_chart_template',
        events: {
            'click .o_chart_legend_item': '_onLegendClick',
            'click .o_chart_export_btn': '_onExportChart',
        },

        init: function (parent, options) {
            this._super.apply(this, arguments);
            this.options = options || {};
            this.chart = null;
            this.data = {};
        },

        willStart: function () {
            return this._super.apply(this, arguments).then(() => {
                return this._loadChartData();
            });
        },

        start: function () {
            var self = this;
            return this._super.apply(this, arguments).then(() => {
                self._initializeChart();
            });
        },

        destroy: function () {
            if (this.chart) {
                this.chart.destroy();
            }
            this._super.apply(this, arguments);
        },

        _loadChartData: function () {
            var self = this;
            return this._rpc({
                model: 'forecast.plan',
                method: 'get_forecast_trend_data',
                args: [this.options],
            }).then(function (data) {
                self.data = data;
                return data;
            });
        },

        _initializeChart: function () {
            var ctx = this.el.querySelector('canvas');
            if (!ctx) return;

            var chartData = {
                labels: this.data.labels || [],
                datasets: [{
                    label: _t('Forecasted Demand'),
                    data: this.data.forecast || [],
                    borderColor: ChartUtils.colors.primary,
                    backgroundColor: ChartUtils.generateGradient(ChartUtils.colors.primary),
                    fill: true,
                    tension: 0.4,
                }, {
                    label: _t('Actual Demand'),
                    data: this.data.actual || [],
                    borderColor: ChartUtils.colors.success,
                    backgroundColor: ChartUtils.generateGradient(ChartUtils.colors.success),
                    fill: true,
                    tension: 0.4,
                }]
            };

            var options = ChartUtils.getDefaultOptions('line');
            options.plugins.title = {
                display: true,
                text: _t('Forecast vs Actual Demand Trend'),
                font: {
                    size: 16,
                    weight: 'bold',
                },
            };

            this.chart = new Chart(ctx, {
                type: 'line',
                data: chartData,
                options: options,
            });
        },

        _onLegendClick: function (ev) {
            var datasetIndex = parseInt(ev.currentTarget.dataset.datasetIndex);
            if (this.chart) {
                var meta = this.chart.getDatasetMeta(datasetIndex);
                meta.hidden = !meta.hidden;
                this.chart.update();
            }
        },

        _onExportChart: function (ev) {
            ev.preventDefault();
            if (this.chart) {
                var url = this.chart.toBase64Image();
                var link = document.createElement('a');
                link.download = 'forecast_trend_chart.png';
                link.href = url;
                link.click();
            }
        },

        updateData: function (newData) {
            this.data = newData;
            if (this.chart) {
                this.chart.data.labels = this.data.labels || [];
                this.chart.data.datasets[0].data = this.data.forecast || [];
                this.chart.data.datasets[1].data = this.data.actual || [];
                this.chart.update();
            }
        },
    });

    var AccuracyMetricsChart = Widget.extend({
        template: 'accuracy_metrics_chart_template',
        events: {
            'click .o_chart_legend_item': '_onLegendClick',
            'click .o_chart_export_btn': '_onExportChart',
        },

        init: function (parent, options) {
            this._super.apply(this, arguments);
            this.options = options || {};
            this.chart = null;
            this.data = {};
        },

        willStart: function () {
            return this._super.apply(this, arguments).then(() => {
                return this._loadChartData();
            });
        },

        start: function () {
            var self = this;
            return this._super.apply(this, arguments).then(() => {
                self._initializeChart();
            });
        },

        destroy: function () {
            if (this.chart) {
                this.chart.destroy();
            }
            this._super.apply(this, arguments);
        },

        _loadChartData: function () {
            var self = this;
            return this._rpc({
                model: 'forecast.accuracy',
                method: 'get_accuracy_metrics_data',
                args: [this.options],
            }).then(function (data) {
                self.data = data;
                return data;
            });
        },

        _initializeChart: function () {
            var ctx = this.el.querySelector('canvas');
            if (!ctx) return;

            var chartData = {
                labels: this.data.labels || [],
                datasets: [{
                    label: _t('MAPE (%)'),
                    data: this.data.mape || [],
                    backgroundColor: ChartUtils.colors.warning,
                    borderColor: ChartUtils.colors.warning,
                    borderWidth: 1,
                }, {
                    label: _t('RMSE'),
                    data: this.data.rmse || [],
                    backgroundColor: ChartUtils.colors.danger,
                    borderColor: ChartUtils.colors.danger,
                    borderWidth: 1,
                }, {
                    label: _t('MAE'),
                    data: this.data.mae || [],
                    backgroundColor: ChartUtils.colors.info,
                    borderColor: ChartUtils.colors.info,
                    borderWidth: 1,
                }]
            };

            var options = ChartUtils.getDefaultOptions('bar');
            options.plugins.title = {
                display: true,
                text: _t('Forecast Accuracy Metrics'),
                font: {
                    size: 16,
                    weight: 'bold',
                },
            };

            this.chart = new Chart(ctx, {
                type: 'bar',
                data: chartData,
                options: options,
            });
        },

        _onLegendClick: function (ev) {
            var datasetIndex = parseInt(ev.currentTarget.dataset.datasetIndex);
            if (this.chart) {
                var meta = this.chart.getDatasetMeta(datasetIndex);
                meta.hidden = !meta.hidden;
                this.chart.update();
            }
        },

        _onExportChart: function (ev) {
            ev.preventDefault();
            if (this.chart) {
                var url = this.chart.toBase64Image();
                var link = document.createElement('a');
                link.download = 'accuracy_metrics_chart.png';
                link.href = url;
                link.click();
            }
        },

        updateData: function (newData) {
            this.data = newData;
            if (this.chart) {
                this.chart.data.labels = this.data.labels || [];
                this.chart.data.datasets[0].data = this.data.mape || [];
                this.chart.data.datasets[1].data = this.data.rmse || [];
                this.chart.data.datasets[2].data = this.data.mae || [];
                this.chart.update();
            }
        },
    });

    var InventoryStatusChart = Widget.extend({
        template: 'inventory_status_chart_template',
        events: {
            'click .o_chart_legend_item': '_onLegendClick',
            'click .o_chart_export_btn': '_onExportChart',
        },

        init: function (parent, options) {
            this._super.apply(this, arguments);
            this.options = options || {};
            this.chart = null;
            this.data = {};
        },

        willStart: function () {
            return this._super.apply(this, arguments).then(() => {
                return this._loadChartData();
            });
        },

        start: function () {
            var self = this;
            return this._super.apply(this, arguments).then(() => {
                self._initializeChart();
            });
        },

        destroy: function () {
            if (this.chart) {
                this.chart.destroy();
            }
            this._super.apply(this, arguments);
        },

        _loadChartData: function () {
            var self = this;
            return this._rpc({
                model: 'stock.quant',
                method: 'get_inventory_status_data',
                args: [this.options],
            }).then(function (data) {
                self.data = data;
                return data;
            });
        },

        _initializeChart: function () {
            var ctx = this.el.querySelector('canvas');
            if (!ctx) return;

            var chartData = {
                labels: this.data.labels || [],
                datasets: [{
                    data: this.data.values || [],
                    backgroundColor: [
                        ChartUtils.colors.success,
                        ChartUtils.colors.warning,
                        ChartUtils.colors.danger,
                        ChartUtils.colors.secondary,
                    ],
                    borderWidth: 2,
                    borderColor: '#fff',
                }]
            };

            var options = {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: {
                            usePointStyle: true,
                            padding: 20,
                            font: {
                                size: 12,
                            },
                        },
                    },
                    title: {
                        display: true,
                        text: _t('Inventory Status Distribution'),
                        font: {
                            size: 16,
                            weight: 'bold',
                        },
                    },
                    tooltip: {
                        callbacks: {
                            label: function (context) {
                                var label = context.label || '';
                                var value = context.parsed;
                                var total = context.dataset.data.reduce((a, b) => a + b, 0);
                                var percentage = ((value / total) * 100).toFixed(1);
                                return label + ': ' + value + ' (' + percentage + '%)';
                            },
                        },
                    },
                },
            };

            this.chart = new Chart(ctx, {
                type: 'doughnut',
                data: chartData,
                options: options,
            });
        },

        _onLegendClick: function (ev) {
            var datasetIndex = parseInt(ev.currentTarget.dataset.datasetIndex);
            if (this.chart) {
                var meta = this.chart.getDatasetMeta(datasetIndex);
                meta.hidden = !meta.hidden;
                this.chart.update();
            }
        },

        _onExportChart: function (ev) {
            ev.preventDefault();
            if (this.chart) {
                var url = this.chart.toBase64Image();
                var link = document.createElement('a');
                link.download = 'inventory_status_chart.png';
                link.href = url;
                link.click();
            }
        },

        updateData: function (newData) {
            this.data = newData;
            if (this.chart) {
                this.chart.data.labels = this.data.labels || [];
                this.chart.data.datasets[0].data = this.data.values || [];
                this.chart.update();
            }
        },
    });

    // Register widgets
    widgetRegistry.add('forecast_trend_chart', ForecastTrendChart);
    widgetRegistry.add('accuracy_metrics_chart', AccuracyMetricsChart);
    widgetRegistry.add('inventory_status_chart', InventoryStatusChart);

    return {
        ChartUtils: ChartUtils,
        ForecastTrendChart: ForecastTrendChart,
        AccuracyMetricsChart: AccuracyMetricsChart,
        InventoryStatusChart: InventoryStatusChart,
    };
});
