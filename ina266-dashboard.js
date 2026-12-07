// SPDX-License-Identifier: GPL-3.0-only
// Copyright (C) 2026 INA266 Power Dashboard contributors
(function () {
    if (window.__ina266PowerPanelComponent) return;

    const objectName = 'ina226 power';
    const fields = [
        ['bus_voltage', 'Busspannung'],
        ['current', 'Strom'],
        ['power', 'Leistung'],
        ['shunt_voltage', 'Shuntspannung']
    ];

    const style = document.createElement('style');
    style.textContent = `
        .ina266-power-heading {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 12px;
            margin: 16px 16px 10px;
            font-weight: 600;
        }
        .ina266-power-status {
            font-size: 12px;
            font-weight: 400;
            color: #4caf50;
        }
        .ina266-power-status.is-offline {
            color: #f44336;
        }
        .ina266-power-grid {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 8px;
            padding: 0 16px 16px;
        }
        .ina266-power-metric {
            min-width: 0;
            padding: 8px;
            background: rgba(127, 127, 127, 0.1);
            border-radius: 4px;
        }
        .ina266-power-label {
            opacity: 0.65;
            font-size: 11px;
            text-transform: uppercase;
        }
        .ina266-power-value {
            margin-top: 4px;
            font-family: monospace;
            font-size: 18px;
            font-weight: 600;
        }
    `;
    document.head.appendChild(style);

    window.__ina266PowerPanelComponent = {
        name: 'Ina226PowerPanel',

        data() {
            return {
                status: 'Verbinde …',
                offline: false,
                updating: false,
                timer: null,
                values: {
                    bus_voltage: '-- V',
                    current: '-- A',
                    power: '-- W',
                    shunt_voltage: '-- mV'
                }
            };
        },

        mounted() {
            this.updatePanel();
            this.timer = window.setInterval(() => this.updatePanel(), 1000);
        },

        beforeDestroy() {
            window.clearInterval(this.timer);
        },

        methods: {
            async updatePanel() {
                if (this.updating) return;
                this.updating = true;

                try {
                    const url = `${window.location.protocol}//${window.location.hostname}:7125/printer/objects/query?${encodeURIComponent(objectName)}`;
                    const response = await fetch(url, { cache: 'no-store' });
                    if (!response.ok) throw new Error(`Moonraker HTTP ${response.status}`);

                    const payload = await response.json();
                    const values = payload.result && payload.result.status && payload.result.status[objectName];
                    if (!values) throw new Error('INA226-Daten fehlen');

                    const metrics = [
                        ['bus_voltage', values.bus_voltage, 2, ' V'],
                        ['current', values.current, 3, ' A'],
                        ['power', values.power, 2, ' W'],
                        ['shunt_voltage', values.shunt_voltage * 1000, 3, ' mV']
                    ];

                    for (const [field, value, precision, unit] of metrics) {
                        if (!Number.isFinite(value)) throw new Error(`Ungültiger Wert: ${field}`);
                        this.$set(this.values, field, `${value.toFixed(precision)}${unit}`);
                    }

                    this.offline = false;
                    this.status = `Live · ${new Date().toLocaleTimeString('de-DE')}`;
                } catch (error) {
                    this.offline = true;
                    this.status = error instanceof Error ? error.message : String(error);
                } finally {
                    this.updating = false;
                }
            }
        },

        render(h) {
            return h('v-card', {
                class: ['ina266-power-card', 'mb-3', 'mb-md-6'],
                attrs: { 'aria-label': 'INA266 Power' }
            }, [
                h('div', { class: 'ina266-power-heading' }, [
                    h('span', 'INA266 Power'),
                    h('span', {
                        class: ['ina266-power-status', this.offline ? 'is-offline' : '']
                    }, [this.status])
                ]),
                h('div', { class: 'ina266-power-grid' }, fields.map(([field, label]) =>
                    h('div', { key: field, class: 'ina266-power-metric' }, [
                        h('div', { class: 'ina266-power-label' }, [label]),
                        h('div', { class: 'ina266-power-value' }, [this.values[field]])
                    ])
                ))
            ]);
        }
    };
})();
