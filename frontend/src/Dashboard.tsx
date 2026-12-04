import {
  Activity,
  AlertTriangle,
  Bell,
  Check,
  ChevronDown,
  CircleAlert,
  Cpu,
  LoaderCircle,
  Plus,
  RefreshCw,
  Router,
  Search,
  Server,
  ShieldCheck,
  SlidersHorizontal,
  X,
} from 'lucide-react'
import type { ReactNode, FormEvent } from 'react'
import { useDeferredValue, useEffect, useRef, useState, startTransition } from 'react'
import {
  createDevice,
  getDeviceAnalytics,
  getDevices,
  type Device,
  type DeviceAnalytics,
  type DeviceStatus,
  type DeviceType,
  type NewDevice,
} from './api'
import './dashboard.css'

const deviceTypes: DeviceType[] = ['router', 'switch', 'server']
const typeIcons = { router: Router, switch: Cpu, server: Server }
const emptyDevice: NewDevice = {
  device_id: '',
  name: '',
  device_type: 'router',
  ip_address: '',
  status: 'online',
}

function capitalize(value: string) {
  return value.charAt(0).toUpperCase() + value.slice(1)
}

function formatTime(value: string) {
  return new Intl.DateTimeFormat(undefined, {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  }).format(new Date(value))
}

export default function Dashboard() {
  const [inventory, setInventory] = useState<Device[] | null>(null)
  const [devices, setDevices] = useState<Device[] | null>(null)
  const [analytics, setAnalytics] = useState<DeviceAnalytics | null>(null)
  const [inventoryLoading, setInventoryLoading] = useState(true)
  const [devicesLoading, setDevicesLoading] = useState(true)
  const [analyticsLoading, setAnalyticsLoading] = useState(true)
  const [inventoryError, setInventoryError] = useState('')
  const [devicesError, setDevicesError] = useState('')
  const [analyticsError, setAnalyticsError] = useState('')
  const [search, setSearch] = useState('')
  const deferredSearch = useDeferredValue(search)
  const [status, setStatus] = useState<DeviceStatus | ''>('')
  const [deviceType, setDeviceType] = useState<DeviceType | ''>('')
  const [refreshKey, setRefreshKey] = useState(0)
  const [dialogOpen, setDialogOpen] = useState(false)
  const [notice, setNotice] = useState('')
  const [updatedAt, setUpdatedAt] = useState<Date | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    getDevices({}, controller.signal)
      .then((result) => {
        setInventory(result)
        setUpdatedAt(new Date())
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === 'AbortError') return
        setInventoryError(error instanceof Error ? error.message : 'Unable to load the inventory.')
      })
      .finally(() => {
        if (!controller.signal.aborted) setInventoryLoading(false)
      })
    return () => controller.abort()
  }, [refreshKey])

  useEffect(() => {
    const controller = new AbortController()
    getDeviceAnalytics(controller.signal)
      .then(setAnalytics)
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === 'AbortError') return
        setAnalyticsError(error instanceof Error ? error.message : 'Unable to load analytics.')
      })
      .finally(() => {
        if (!controller.signal.aborted) setAnalyticsLoading(false)
      })
    return () => controller.abort()
  }, [refreshKey])

  useEffect(() => {
    const controller = new AbortController()
    const timer = window.setTimeout(() => {
      getDevices(
        { search: deferredSearch, status, device_type: deviceType },
        controller.signal,
      )
        .then((result) => startTransition(() => setDevices(result)))
        .catch((error: unknown) => {
          if (error instanceof DOMException && error.name === 'AbortError') return
          setDevicesError(error instanceof Error ? error.message : 'Unable to load devices.')
        })
        .finally(() => {
          if (!controller.signal.aborted) setDevicesLoading(false)
        })
    }, 140)
    return () => {
      window.clearTimeout(timer)
      controller.abort()
    }
  }, [deferredSearch, status, deviceType, refreshKey])

  const counts = (inventory ?? []).reduce(
    (total, device) => {
      total.total += 1
      total[device.status] += 1
      return total
    },
    { total: 0, online: 0, offline: 0 },
  )
  const hasFilters = Boolean(search.trim() || status || deviceType)
  const apiChecking = inventoryLoading || analyticsLoading
  const apiUnavailable = Boolean(inventoryError || analyticsError || devicesError)
  const apiState = apiChecking ? 'Checking API' : apiUnavailable ? 'API unavailable' : 'API connected'

  function refresh() {
    setInventoryLoading(true)
    setAnalyticsLoading(true)
    setDevicesLoading(true)
    setInventoryError('')
    setAnalyticsError('')
    setDevicesError('')
    setRefreshKey((current) => current + 1)
  }

  function clearFilters() {
    setDevicesLoading(true)
    setDevicesError('')
    setSearch('')
    setStatus('')
    setDeviceType('')
  }

  function updateSearch(value: string) {
    setDevicesLoading(true)
    setDevicesError('')
    setSearch(value)
  }

  function updateStatus(value: DeviceStatus | '') {
    setDevicesLoading(true)
    setDevicesError('')
    setStatus(value)
  }

  function updateDeviceType(value: DeviceType | '') {
    setDevicesLoading(true)
    setDevicesError('')
    setDeviceType(value)
  }

  function deviceCreated(device: Device) {
    setDialogOpen(false)
    setNotice(`${device.name} was added to the inventory.`)
    refresh()
  }

  return (
    <div className="app-shell">
      <aside className="sidebar" aria-label="Main navigation">
        <a className="brand" href="#overview" aria-label="NetPulse overview">
          <span className="brand-mark"><Activity size={20} strokeWidth={2.2} /></span>
          <span className="brand-name">netpulse<span>.</span></span>
        </a>
        <div className="sidebar-label">WORKSPACE</div>
        <nav className="side-nav">
          <a className="nav-item active" href="#overview"><Activity size={16} /> Overview</a>
          <a className="nav-item" href="#inventory"><Cpu size={16} /> Devices</a>
          <a className="nav-item" href="#alerts"><Bell size={16} /> Alerts<span className="nav-count">{analytics?.total_alerts ?? '–'}</span></a>
        </nav>
        <div className="sidebar-grow" />
        <div className="system-status">
          <span className="system-check"><ShieldCheck size={17} /></span>
          <span><strong>System status</strong><small><i className={`live-dot ${apiUnavailable ? 'disconnected' : ''}`} /> {apiState}</small></span>
        </div>
        <div className="sidebar-foot">NETPULSE OPERATIONS <span>v1.0</span></div>
      </aside>

      <main className="main" id="overview">
        <header className="topbar">
          <div className="breadcrumb"><span>Network operations</span><b>/</b> Fleet overview</div>
          <div className="top-actions">
            <span className="api-state"><i className={`live-dot ${apiUnavailable ? 'disconnected' : ''}`} /> {apiState}</span>
            <button className="icon-button" type="button" title="Refresh dashboard" aria-label="Refresh dashboard" onClick={refresh} disabled={inventoryLoading}>
              <RefreshCw size={16} className={inventoryLoading && inventory ? 'spin' : ''} />
            </button>
            <button className="primary-button" type="button" onClick={() => setDialogOpen(true)}><Plus size={16} /> Add device</button>
          </div>
        </header>

        {notice && <div className="toast" role="status"><span><Check size={14} /></span>{notice}<button type="button" aria-label="Dismiss message" onClick={() => setNotice('')}><X size={14} /></button></div>}

        <div className="content-wrap">
          <section className="page-heading">
            <div>
              <div className="eyebrow"><i className="live-dot" /> LIVE INVENTORY</div>
              <h1>Network overview</h1>
              <p>Monitor device health, fleet distribution, and recent alerts.</p>
            </div>
            <div className="updated-at"><span>LAST UPDATED</span><strong>{updatedAt ? updatedAt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '–'}</strong></div>
          </section>

          {inventoryError && <div className="error-banner" role="alert"><CircleAlert size={18} /><div><strong>Unable to load inventory</strong><span>{inventoryError}</span></div><button className="secondary-button" type="button" onClick={refresh}>Retry</button></div>}

          <section className="summary-grid" aria-label="Device summary">
            <SummaryCard label="Total devices" value={inventoryLoading && inventory === null ? null : counts.total} detail="Across all locations" kind="total" icon={<Cpu size={18} />} />
            <SummaryCard label="Online" value={inventoryLoading && inventory === null ? null : counts.online} detail="Reporting normally" kind="online" icon={<Activity size={18} />} />
            <SummaryCard label="Offline" value={inventoryLoading && inventory === null ? null : counts.offline} detail={counts.offline ? 'Requires attention' : 'No devices offline'} kind="offline" icon={<AlertTriangle size={18} />} />
          </section>

          <section className="analytics-grid">
            <DeviceAnalyticsPanel analytics={analytics} loading={analyticsLoading} error={analyticsError} />
            <AlertAnalyticsPanel analytics={analytics} loading={analyticsLoading} error={analyticsError} />
          </section>

          <section className="inventory-panel" id="inventory" aria-labelledby="inventory-title">
            <div className="inventory-heading">
              <div className="inventory-title-wrap"><div className="section-label">FLEET</div><h2 id="inventory-title">Device inventory</h2><p>{devices ? `${devices.length} device${devices.length === 1 ? '' : 's'} shown` : 'Loading inventory'}</p></div>
              <div className="filters">
                <label className="search-box"><Search size={16} aria-hidden="true" /><span className="sr-only">Search device name, ID, or IP</span><input type="search" placeholder="Search name, ID or IP" value={search} onChange={(event) => updateSearch(event.target.value)} />{search && <button type="button" aria-label="Clear search" onClick={() => updateSearch('')}><X size={14} /></button>}</label>
                <label className="filter-select"><SlidersHorizontal size={14} aria-hidden="true" /><span className="sr-only">Filter by status</span><select value={status} onChange={(event) => updateStatus(event.target.value as DeviceStatus | '')}><option value="">All statuses</option><option value="online">Online</option><option value="offline">Offline</option></select><ChevronDown size={13} aria-hidden="true" /></label>
                <label className="filter-select"><span className="sr-only">Filter by device type</span><select value={deviceType} onChange={(event) => updateDeviceType(event.target.value as DeviceType | '')}><option value="">All types</option>{deviceTypes.map((type) => <option value={type} key={type}>{capitalize(type)}</option>)}</select><ChevronDown size={13} aria-hidden="true" /></label>
                {hasFilters && <button className="clear-button" type="button" onClick={clearFilters}>Clear filters</button>}
              </div>
            </div>

            {devicesError && <div className="inline-error" role="alert"><CircleAlert size={16} />{devicesError}<button type="button" onClick={refresh}>Retry</button></div>}
            <div className="table-scroll">
              <table className="device-table">
                <thead><tr><th scope="col">Device</th><th scope="col">Type</th><th scope="col">IP address</th><th scope="col">Status</th><th scope="col" className="health-heading">Health</th></tr></thead>
                <tbody>
                  {devicesLoading && devices === null ? <LoadingRows /> : devices?.length ? devices.map((device) => <DeviceRow key={device.device_id} device={device} />) : !devicesError ? <tr><td colSpan={5}><EmptyState hasFilters={hasFilters} onClear={clearFilters} /></td></tr> : null}
                </tbody>
              </table>
            </div>
            <div className="table-footer"><span><i className="live-dot" /> Live data from NetPulse API</span><span>{devicesLoading ? 'Updating…' : `${devices?.length ?? 0} records`}</span></div>
          </section>
          <footer className="page-footer"><span>NETPULSE · NETWORK MONITORING</span><span>Inventory updates from the SQLite-backed API</span></footer>
        </div>
      </main>
      {dialogOpen && <AddDeviceDialog onClose={() => setDialogOpen(false)} onCreated={deviceCreated} />}
    </div>
  )
}

function SummaryCard({ label, value, detail, kind, icon }: { label: string; value: number | null; detail: string; kind: 'total' | 'online' | 'offline'; icon: ReactNode }) {
  return <article className={`summary-card ${kind}`}><div className="summary-top"><span>{label}</span><span className="summary-icon">{icon}</span></div>{value === null ? <div className="metric-skeleton" /> : <div className="summary-value">{value.toLocaleString()}</div>}<div className="summary-detail">{kind !== 'total' && <i className={`status-mark ${kind}`} />}{detail}</div></article>
}

function DeviceAnalyticsPanel({ analytics, loading, error }: { analytics: DeviceAnalytics | null; loading: boolean; error: string }) {
  return <section className="panel device-analytics" aria-labelledby="device-analytics-title">
    <div className="panel-heading"><div><div className="section-label">DISTRIBUTION</div><h2 id="device-analytics-title">Device analytics</h2></div><span className="panel-icon"><Activity size={17} /></span></div>
    <div className="legend"><span><i className="legend-online" /> Online</span><span><i className="legend-offline" /> Offline</span></div>
    {loading ? <div className="analytics-skeleton" /> : error ? <div className="panel-message" role="alert">{error}</div> : analytics?.devices_by_type.length ? <div className="type-bars">{analytics.devices_by_type.map((item) => {
      const Icon = typeIcons[item.device_type as DeviceType] ?? Server
      const onlineWidth = item.total_devices ? (item.online_devices / item.total_devices) * 100 : 0
      const offlineWidth = item.total_devices ? (item.offline_devices / item.total_devices) * 100 : 0
      return <div className="type-bar-row" key={item.device_type}><div className="type-label"><span className="type-icon"><Icon size={15} /></span><span>{capitalize(item.device_type)}</span><strong>{item.total_devices}</strong></div><div className="stacked-bar" role="img" aria-label={`${capitalize(item.device_type)}: ${item.online_devices} online and ${item.offline_devices} offline`}><span className="stacked-online" style={{ width: `${onlineWidth}%` }} /><span className="stacked-offline" style={{ width: `${offlineWidth}%` }} /></div><div className="bar-totals"><span>{item.online_devices} online</span><span>{item.offline_devices} offline</span></div></div>
    })}</div> : <div className="panel-message">No device analytics available.</div>}
    {analytics && <div className="panel-footnote"><span>{analytics.devices_by_type.length} device types</span><span>{analytics.total_devices} devices analyzed</span></div>}
  </section>
}

function AlertAnalyticsPanel({ analytics, loading, error }: { analytics: DeviceAnalytics | null; loading: boolean; error: string }) {
  return <section className="panel alert-analytics" id="alerts" aria-labelledby="alert-analytics-title">
    <div className="panel-heading"><div><div className="section-label">SIGNALS</div><h2 id="alert-analytics-title">Alert analytics</h2></div><span className="panel-icon alert-icon"><Bell size={17} /></span></div>
    {loading ? <div className="analytics-skeleton" /> : error ? <div className="panel-message" role="alert">{error}</div> : analytics ? <>
      <div className="alert-metrics"><div><span>Total alerts</span><strong>{analytics.total_alerts}</strong></div><div><span>Repeat devices</span><strong className="repeat-number">{analytics.repeated_alert_devices.length}</strong><small>2+ alerts</small></div></div>
      {analytics.repeated_alert_devices.length > 0 && <div className="repeat-list"><div className="subsection-heading"><span>REPEATED ALERTS</span><span>{analytics.repeated_alert_devices.length} DEVICE{analytics.repeated_alert_devices.length === 1 ? '' : 'S'}</span></div>{analytics.repeated_alert_devices.slice(0, 2).map((item) => <div className="repeat-row" key={item.device_id}><span className="repeat-icon"><AlertTriangle size={14} /></span><span className="repeat-device"><strong>{item.device_name}</strong><small>{item.device_id}</small></span><span className="alert-count">{item.alert_count}<small> alerts</small></span></div>)}</div>}
      <div className="latest-list"><div className="subsection-heading"><span>LATEST ALERTS</span><span>{analytics.latest_alerts.length} RECENT</span></div>{analytics.latest_alerts.length ? analytics.latest_alerts.slice(0, 3).map((alert) => <article className="latest-alert" key={alert.alert_id}><span className="latest-icon"><Bell size={13} /></span><span className="latest-copy"><strong>{alert.device_name}</strong><small>{alert.message}</small></span><time dateTime={alert.timestamp}>{formatTime(alert.timestamp)}</time></article>) : <p className="no-alerts">No alerts recorded.</p>}</div>
    </> : <div className="panel-message">No alert analytics available.</div>}
  </section>
}

function DeviceRow({ device }: { device: Device }) {
  const Icon = typeIcons[device.device_type] ?? Server
  return <tr><td><div className="device-cell"><span className={`device-icon ${device.device_type}`}><Icon size={15} /></span><span className="device-copy"><strong>{device.name}</strong><code>{device.device_id}</code></span></div></td><td><span className="device-type-text">{capitalize(device.device_type)}</span></td><td><code className="ip-address">{device.ip_address}</code></td><td><span className={`status-badge ${device.status}`}><i className="status-mark" />{capitalize(device.status)}</span></td><td className="health-cell"><span className={`health-text ${device.status}`}><span className="signal-bars"><i /><i /><i /><i /></span>{device.status === 'online' ? 'Stable' : 'No signal'}</span></td></tr>
}

function LoadingRows() {
  return <>{Array.from({ length: 5 }, (_, index) => <tr className="loading-row" key={index}><td colSpan={5}><span /></td></tr>)}</>
}

function EmptyState({ hasFilters, onClear }: { hasFilters: boolean; onClear: () => void }) {
  return <div className="empty-state"><span className="empty-icon">{hasFilters ? <Search size={20} /> : <Cpu size={20} />}</span><strong>{hasFilters ? 'No devices match these filters' : 'No devices registered yet'}</strong><span>{hasFilters ? 'Try another search or clear the selected filters.' : 'Add a device to start building your inventory.'}</span>{hasFilters && <button className="text-button" type="button" onClick={onClear}>Clear filters</button>}</div>
}

function AddDeviceDialog({ onClose, onCreated }: { onClose: () => void; onCreated: (device: Device) => void }) {
  const [form, setForm] = useState<NewDevice>(emptyDevice)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const firstField = useRef<HTMLInputElement>(null)
  const dialogRef = useRef<HTMLElement>(null)
  const closeRef = useRef(onClose)
  const submittingRef = useRef(submitting)

  useEffect(() => {
    closeRef.current = onClose
    submittingRef.current = submitting
  }, [onClose, submitting])

  useEffect(() => {
    firstField.current?.focus()
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !submittingRef.current) closeRef.current()
      if (event.key !== 'Tab' || !dialogRef.current) return
      const focusable = dialogRef.current.querySelectorAll<HTMLElement>(
        'button:not([disabled]), input:not([disabled]), select:not([disabled])',
      )
      const first = focusable.item(0)
      const last = focusable.item(focusable.length - 1)
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault()
        last?.focus()
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault()
        first?.focus()
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [])

  function update<K extends keyof NewDevice>(key: K, value: NewDevice[K]) {
    setForm((current) => ({ ...current, [key]: value }))
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    const ipv4Pattern = /^(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}$/
    if (!form.name.trim() || !form.device_id.trim()) {
      setError('Device ID and device name are required.')
      return
    }
    if (!ipv4Pattern.test(form.ip_address.trim())) {
      setError('Enter a valid IPv4 address, for example 192.168.10.20.')
      return
    }
    setSubmitting(true)
    try {
      const created = await createDevice({ ...form, device_id: form.device_id.trim(), name: form.name.trim(), ip_address: form.ip_address.trim() })
      onCreated(created)
    } catch (submitError) {
      setError(submitError instanceof Error ? submitError.message : 'Unable to register this device.')
    } finally {
      setSubmitting(false)
    }
  }

  return <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget && !submitting) onClose() }}><section ref={dialogRef} className="device-dialog" role="dialog" aria-modal="true" aria-labelledby="dialog-title" aria-describedby="dialog-description"><div className="dialog-heading"><div><span className="dialog-mark"><Plus size={18} /></span><span><h2 id="dialog-title">Add device</h2><p id="dialog-description">Register a device in the live network inventory.</p></span></div><button className="icon-button" type="button" aria-label="Close dialog" onClick={onClose} disabled={submitting}><X size={17} /></button></div><form className="device-form" onSubmit={submit}>
    <label className="form-field"><span>Device ID <b>Required</b></span><input ref={firstField} value={form.device_id} onChange={(event) => update('device_id', event.target.value)} placeholder="e.g. RTR-106" autoComplete="off" required /></label>
    <label className="form-field"><span>Device name <b>Required</b></span><input value={form.name} onChange={(event) => update('name', event.target.value)} placeholder="e.g. Chennai Edge Router" required /></label>
    <div className="form-row"><label className="form-field"><span>Device type <b>Required</b></span><span className="form-select"><select value={form.device_type} onChange={(event) => update('device_type', event.target.value as DeviceType)}>{deviceTypes.map((type) => <option value={type} key={type}>{capitalize(type)}</option>)}</select><ChevronDown size={14} /></span></label><label className="form-field"><span>Initial status</span><span className="form-select"><select value={form.status} onChange={(event) => update('status', event.target.value as DeviceStatus)}><option value="online">Online</option><option value="offline">Offline</option></select><ChevronDown size={14} /></span></label></div>
    <label className="form-field"><span>IPv4 address <b>Required</b></span><input value={form.ip_address} onChange={(event) => update('ip_address', event.target.value)} placeholder="192.168.80.10" inputMode="decimal" autoComplete="off" required /></label>
    {error && <div className="form-error" role="alert"><CircleAlert size={15} />{error}</div>}
    <div className="dialog-actions"><button className="secondary-button" type="button" onClick={onClose} disabled={submitting}>Cancel</button><button className="primary-button" type="submit" disabled={submitting}>{submitting ? <><LoaderCircle size={15} className="spin" /> Adding…</> : <><Plus size={15} /> Add device</>}</button></div>
  </form><div className="dialog-footnote"><ShieldCheck size={14} /> Device records are stored in the NetPulse SQLite database.</div></section></div>
}