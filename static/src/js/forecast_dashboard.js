odoo.define('supply_chain_forecast.dashboard', function (require) {
    'use strict';

    var AbstractAction = require('web.AbstractAction');
    var core = require('web.core');
    var rpc = require('web.rpc');
    var session = require('web.session');
    var widgetRegistry = require('web.widget_registry');
    var Widget = require('web.Widget');

    var QWeb = core.qweb;
    var _t = core._t;

    var ForecastDashboard = AbstractAction.extend({
        template: 'forecast_dashboard_template',
        events: {
            'click .o_generate_forecast_btn': '_onGenerateForecast',
            'click .o_refresh_dashboard_btn': '_onRefreshDashboard',
            'click .o_kpi_card': '_onKpiCardClick',
            'click .o_alert': '_onAlertClick',
            'change .o_date_filter': '_onDateFilterChange',
            'click .o_export_data_btn': '_onExportData',
        },

        init: function (parent, action) {
            this._super.apply(this, arguments);
            this.dashboardData = {};
            this.charts = {};
            this.isLoading = false;
            this.dateFilter = 'month'; // month, quarter, year
        },

        willStart: function () {
            return this._super.apply(this, arguments).then(() => {
                return this._loadDashboardData();
            });
        },

        start: function () {
            var self = this;
            return this._super.apply(this, arguments).then(() => {
                self._initializeCharts();
                self._setupAutoRefresh();
                self._addEventListeners();
            });
        },

        destroy: function () {
            this._clearAutoRefresh();
            this._destroyCharts();
            this._super.apply(this, arguments);
        },

        // Data Loading
        _loadDashboardData: function () {
            var self = this;
            this.isLoading = true;
            this._showLoadingState();

            return rpc.query({
                model: 'forecast.plan',
                method: 'get_dashboard_data',
                args: [{
                    date_filter: this.dateFilter,
                    user_id: session.uid,
                }],
            }).then(function (data) {
                self.dashboardData = data;
                self.isLoading = false;
                self._hideLoadingState();
                return data;
            }).catch(function (error) {
                self.isLoading = false;
                self._hideLoadingState();
                self._showError(_t('Failed to load dashboard data'));
                console.error('Dashboard data loading error:', error);
            });
        },

        // Chart Initialization
        _initializeCharts: function () {
            this._initializeForecastTrendChart();
            this._initializeAccuracyChart();
            this._initializeInventoryChart();
            this._initializeReplenishmentChart();
        },

        _initializeForecastTrendChart: function () {
            var chartData = this.dashboardData.forecast_trend || [];
            var ctx = this.el.querySelector('#forecastTrendChart');
            if (!ctx) return;

            this.charts.forecastTrend = new Chart(ctx, {
                type: 'line',
                data: {
                    labels: chartData.labels || [],
                    datasets: [{
                        label: _t('Forecasted Demand'),
                        data: chartData.forecast || [],
                        borderColor: '#007bff',
                        backgroundColor: 'rgba(0, 123, 255, 0.1)',
                        tension: 0.4,
                    }, {
                        label: _t('Actual Demand'),
                        data: chartData.actual || [],
                        borderColor: '#28a745',
                        backgroundColor: 'rgba(40, 167, 69, 0.1)',
                        tension: 0.4,
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            position: 'top',
                        },
                        title: {
                            display: true,
                            text: _t('Forecast vs Actual Demand Trend')
                        }
                    },
                    scales: {
                        y: {
                            beginAtZero: true,
                            title: {
                                display: true,
                                text: _t('Quantity')
                            }
                        }
                    }
                }
            });
        },

        _initializeAccuracyChart: function () {
            var chartData = this.dashboardData.accuracy_metrics || [];
            var ctx = this.el.querySelector('#accuracyChart');
            if (!ctx) return;

            this.charts.accuracy = new Chart(ctx, {
                type: 'bar',
                data: {
                    labels: chartData.labels || [],
                    datasets: [{
                        label: _t('MAPE (%)'),
                        data: chartData.mape || [],
                        backgroundColor: 'rgba(255, 193, 7, 0.8)',
                        borderColor: '#ffc107',
                        borderWidth: 1,
                    }, {
                        label: _t('RMSE'),
                        data: chartData.rmse || [],
                        backgroundColor: 'rgba(220, 53, 69, 0.8)',
                        borderColor: '#dc3545',
                        borderWidth: 1,
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            position: 'top',
                        },
                        title: {
                            display: true,
                            text: _t('Forecast Accuracy Metrics')
                        }
                    },
                    scales: {
                        y: {
                            beginAtZero: true,
                            title: {
                                display: true,
                                text: _t('Error Value')
                            }
                        }
                    }
                }
            });
        },

        _initializeInventoryChart: function () {
            var chartData = this.dashboardData.inventory_status || [];
            var ctx = this.el.querySelector('#inventoryChart');
            if (!ctx) return;

            this.charts.inventory = new Chart(ctx, {
                type: 'doughnut',
                data: {
                    labels: chartData.labels || [],
                    datasets: [{
                        data: chartData.values || [],
                        backgroundColor: [
                            '#28a745', // Good
                            '#ffc107', // Warning
                            '#dc3545', // Critical
                            '#6c757d', // Out of stock
                        ],
                        borderWidth: 2,
                        borderColor: '#fff',
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            position: 'bottom',
                        },
                        title: {
                            display: true,
                            text: _t('Inventory Status Distribution')
                        }
                    }
                }
            });
        },

        _initializeReplenishmentChart: function () {
            var chartData = this.dashboardData.replenishment_status || [];
            var ctx = this.el.querySelector('#replenishmentChart');
            if (!ctx) return;

            this.charts.replenishment = new Chart(ctx, {
                type: 'bar',
                data: {
                    labels: chartData.labels || [],
                    datasets: [{
                        label: _t('Pending'),
                        data: chartData.pending || [],
                        backgroundColor: 'rgba(255, 193, 7, 0.8)',
                    }, {
                        label: _t('Approved'),
                        data: chartData.approved || [],
                        backgroundColor: 'rgba(40, 167, 69, 0.8)',
                    }, {
                        label: _t('Rejected'),
                        data: chartData.rejected || [],
                        backgroundColor: 'rgba(220, 53, 69, 0.8)',
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            position: 'top',
                        },
                        title: {
                            display: true,
                            text: _t('Replenishment Proposals Status')
                        }
                    },
                    scales: {
                        y: {
                            beginAtZero: true,
                            title: {
                                display: true,
                                text: _t('Count')
                            }
                        }
                    }
                }
            });
        },

        // Event Handlers
        _onGenerateForecast: function (ev) {
            ev.preventDefault();
            var self = this;
            
            this.do_action({
                type: 'ir.actions.act_window',
                res_model: 'forecast.generation.wizard',
                view_mode: 'form',
                target: 'new',
                context: {
                    default_date_filter: this.dateFilter,
                }
            });
        },

        _onRefreshDashboard: function (ev) {
            ev.preventDefault();
            this._loadDashboardData().then(() => {
                this._updateCharts();
                this._updateKPIs();
                this._updateTables();
                this._updateAlerts();
            });
        },

        _onKpiCardClick: function (ev) {
            var kpiType = ev.currentTarget.dataset.kpiType;
            this._navigateToKpiDetail(kpiType);
        },

        _onAlertClick: function (ev) {
            var alertId = ev.currentTarget.dataset.alertId;
            var alertType = ev.currentTarget.dataset.alertType;
            this._handleAlertAction(alertId, alertType);
        },

        _onDateFilterChange: function (ev) {
            this.dateFilter = ev.target.value;
            this._loadDashboardData().then(() => {
                this._updateCharts();
                this._updateKPIs();
            });
        },

        _onExportData: function (ev) {
            ev.preventDefault();
            this._exportDashboardData();
        },

        // Navigation and Actions
        _navigateToKpiDetail: function (kpiType) {
            var actionMap = {
                'forecast_accuracy': {
                    type: 'ir.actions.act_window',
                    res_model: 'forecast.accuracy',
                    view_mode: 'tree,form',
                    domain: [],
                },
                'inventory_turnover': {
                    type: 'ir.actions.act_window',
                    res_model: 'stock.quant',
                    view_mode: 'tree,form',
                    domain: [],
                },
                'replenishment_proposals': {
                    type: 'ir.actions.act_window',
                    res_model: 'replenishment.proposal',
                    view_mode: 'tree,form',
                    domain: [],
                },
                'stockout_risk': {
                    type: 'ir.actions.act_window',
                    res_model: 'forecast.plan',
                    view_mode: 'tree,form',
                    domain: [['stockout_risk', '>', 0.3]],
                }
            };

            if (actionMap[kpiType]) {
                this.do_action(actionMap[kpiType]);
            }
        },

        _handleAlertAction: function (alertId, alertType) {
            switch (alertType) {
                case 'stockout_warning':
                    this.do_action({
                        type: 'ir.actions.act_window',
                        res_model: 'replenishment.proposal',
                        view_mode: 'tree,form',
                        domain: [['product_id', '=', parseInt(alertId)]],
                    });
                    break;
                case 'forecast_accuracy_alert':
                    this.do_action({
                        type: 'ir.actions.act_window',
                        res_model: 'forecast.accuracy',
                        view_mode: 'tree,form',
                        domain: [['forecast_plan_id', '=', parseInt(alertId)]],
                    });
                    break;
                default:
                    console.log('Unknown alert type:', alertType);
            }
        },

        // Utility Methods
        _showLoadingState: function () {
            this.el.classList.add('o_loading');
        },

        _hideLoadingState: function () {
            this.el.classList.remove('o_loading');
        },

        _showError: function (message) {
            this.displayNotification({
                title: _t('Error'),
                message: message,
                type: 'danger',
            });
        },

        _showSuccess: function (message) {
            this.displayNotification({
                title: _t('Success'),
                message: message,
                type: 'success',
            });
        },

        _setupAutoRefresh: function () {
            this.autoRefreshInterval = setInterval(() => {
                this._loadDashboardData();
            }, 300000); // Refresh every 5 minutes
        },

        _clearAutoRefresh: function () {
            if (this.autoRefreshInterval) {
                clearInterval(this.autoRefreshInterval);
            }
        },

        _addEventListeners: function () {
            // Add keyboard shortcuts
            document.addEventListener('keydown', this._onKeyDown.bind(this));
        },

        _onKeyDown: function (ev) {
            if (ev.ctrlKey || ev.metaKey) {
                switch (ev.key) {
                    case 'r':
                        ev.preventDefault();
                        this._onRefreshDashboard(ev);
                        break;
                    case 'g':
                        ev.preventDefault();
                        this._onGenerateForecast(ev);
                        break;
                }
            }
        },

        _updateCharts: function () {
            // Update chart data
            if (this.charts.forecastTrend) {
                this.charts.forecastTrend.data.labels = this.dashboardData.forecast_trend?.labels || [];
                this.charts.forecastTrend.data.datasets[0].data = this.dashboardData.forecast_trend?.forecast || [];
                this.charts.forecastTrend.data.datasets[1].data = this.dashboardData.forecast_trend?.actual || [];
                this.charts.forecastTrend.update();
            }

            if (this.charts.accuracy) {
                this.charts.accuracy.data.labels = this.dashboardData.accuracy_metrics?.labels || [];
                this.charts.accuracy.data.datasets[0].data = this.dashboardData.accuracy_metrics?.mape || [];
                this.charts.accuracy.data.datasets[1].data = this.dashboardData.accuracy_metrics?.rmse || [];
                this.charts.accuracy.update();
            }

            if (this.charts.inventory) {
                this.charts.inventory.data.labels = this.dashboardData.inventory_status?.labels || [];
                this.charts.inventory.data.datasets[0].data = this.dashboardData.inventory_status?.values || [];
                this.charts.inventory.update();
            }

            if (this.charts.replenishment) {
                this.charts.replenishment.data.labels = this.dashboardData.replenishment_status?.labels || [];
                this.charts.replenishment.data.datasets[0].data = this.dashboardData.replenishment_status?.pending || [];
                this.charts.replenishment.data.datasets[1].data = this.dashboardData.replenishment_status?.approved || [];
                this.charts.replenishment.data.datasets[2].data = this.dashboardData.replenishment_status?.rejected || [];
                this.charts.replenishment.update();
            }
        },

        _updateKPIs: function () {
            var kpis = this.dashboardData.kpis || {};
            Object.keys(kpis).forEach(function (kpiKey) {
                var element = this.el.querySelector('[data-kpi="' + kpiKey + '"]');
                if (element) {
                    element.textContent = kpis[kpiKey].value;
                    
                    var changeElement = element.parentNode.querySelector('.o_kpi_change');
                    if (changeElement && kpis[kpiKey].change !== undefined) {
                        changeElement.textContent = kpis[kpiKey].change;
                        changeElement.className = 'o_kpi_change ' + (kpis[kpiKey].change >= 0 ? 'text-success' : 'text-danger');
                    }
                }
            }.bind(this));
        },

        _updateTables: function () {
            // Update table data
            this._updateTopProductsTable();
            this._updateRecentProposalsTable();
        },

        _updateTopProductsTable: function () {
            var tableBody = this.el.querySelector('#topProductsTable tbody');
            if (!tableBody) return;

            var products = this.dashboardData.top_products || [];
            tableBody.innerHTML = '';

            products.forEach(function (product) {
                var row = document.createElement('tr');
                row.innerHTML = `
                    <td>${product.name}</td>
                    <td>${product.forecast_quantity}</td>
                    <td>${product.accuracy}%</td>
                    <td>${product.stockout_risk}%</td>
                    <td>
                        <button class="btn btn-sm btn-primary" data-product-id="${product.id}">
                            ${_t('View')}
                        </button>
                    </td>
                `;
                tableBody.appendChild(row);
            });
        },

        _updateRecentProposalsTable: function () {
            var tableBody = this.el.querySelector('#recentProposalsTable tbody');
            if (!tableBody) return;

            var proposals = this.dashboardData.recent_proposals || [];
            tableBody.innerHTML = '';

            proposals.forEach(function (proposal) {
                var row = document.createElement('tr');
                row.innerHTML = `
                    <td>${proposal.product_name}</td>
                    <td>${proposal.quantity}</td>
                    <td>${proposal.type}</td>
                    <td><span class="badge badge-${proposal.status_color}">${proposal.status}</span></td>
                    <td>${proposal.create_date}</td>
                `;
                tableBody.appendChild(row);
            });
        },

        _updateAlerts: function () {
            var alertsContainer = this.el.querySelector('.o_alerts_list');
            if (!alertsContainer) return;

            var alerts = this.dashboardData.alerts || [];
            alertsContainer.innerHTML = '';

            alerts.forEach(function (alert) {
                var alertElement = document.createElement('div');
                alertElement.className = `o_alert ${alert.type}`;
                alertElement.dataset.alertId = alert.id;
                alertElement.dataset.alertType = alert.alert_type;
                alertElement.innerHTML = `
                    <div class="o_alert_title">${alert.title}</div>
                    <div class="o_alert_message">${alert.message}</div>
                    <div class="o_alert_time">${alert.time}</div>
                `;
                alertsContainer.appendChild(alertElement);
            });
        },

        _exportDashboardData: function () {
            var self = this;
            rpc.query({
                model: 'forecast.plan',
                method: 'export_dashboard_data',
                args: [{
                    date_filter: this.dateFilter,
                    format: 'xlsx',
                }],
            }).then(function (result) {
                if (result.url) {
                    window.open(result.url, '_blank');
                    self._showSuccess(_t('Dashboard data exported successfully'));
                }
            }).catch(function (error) {
                self._showError(_t('Failed to export dashboard data'));
                console.error('Export error:', error);
            });
        },

        _destroyCharts: function () {
            Object.keys(this.charts).forEach(function (chartKey) {
                if (this.charts[chartKey]) {
                    this.charts[chartKey].destroy();
                }
            }.bind(this));
        },
    });

    core.action_registry.add('forecast_dashboard_action', ForecastDashboard);

    return ForecastDashboard;
});
