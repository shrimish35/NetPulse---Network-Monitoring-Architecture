export type DeviceType = 'router' | 'switch' | 'server'
export type DeviceStatus = 'online' | 'offline'

export interface Device {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
}

export interface DeviceTypeAnalytics {
  device_type: string
  total_devices: number
  online_devices: number
  offline_devices: number
}

export interface DeviceAlertAnalytics {
  device_id: string
  device_name: string
  alert_count: number
}

export interface LatestAlertAnalytics {
  alert_id: number
  device_id: string
  device_name: string
  message: string
  timestamp: string
}

export interface DeviceAnalytics {
  total_devices: number
  online_devices: number
  offline_devices: number
  devices_by_type: DeviceTypeAnalytics[]
  total_alerts: number
  alert_counts_by_device: DeviceAlertAnalytics[]
  repeated_alert_devices: DeviceAlertAnalytics[]
  latest_alerts: LatestAlertAnalytics[]
}

export interface DeviceFilters {
  search?: string
  status?: DeviceStatus | ''
  device_type?: DeviceType | ''
}

export interface NewDevice {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(path, {
      ...init,
      headers: {
        ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
        ...init?.headers,
      },
    })
  } catch (error) {
    if (init?.signal?.aborted || (error instanceof DOMException && error.name === 'AbortError')) {
      throw error
    }
    throw new Error('Could not reach NetPulse. Check that the API server is running.')
  }

  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null)
    const detail =
      typeof body === 'object' && body !== null && 'detail' in body
        ? body.detail
        : undefined
    const message = Array.isArray(detail)
      ? detail
          .map((item) =>
            typeof item === 'object' && item !== null && 'msg' in item ? item.msg : '',
          )
          .filter(Boolean)
          .join(' ')
      : typeof detail === 'string'
        ? detail
        : `Request failed with status ${response.status}.`
    throw new Error(message)
  }

  return response.json() as Promise<T>
}

export function getDevices(
  filters: DeviceFilters = {},
  signal?: AbortSignal,
): Promise<Device[]> {
  const params = new URLSearchParams()
  if (filters.search?.trim()) params.set('search', filters.search.trim())
  if (filters.status) params.set('status', filters.status)
  if (filters.device_type) params.set('device_type', filters.device_type)
  const query = params.toString()
  return request<Device[]>(`/devices${query ? `?${query}` : ''}`, { signal })
}

export function getDeviceAnalytics(signal?: AbortSignal): Promise<DeviceAnalytics> {
  return request<DeviceAnalytics>('/analytics/devices', { signal })
}

export function createDevice(device: NewDevice): Promise<Device> {
  return request<Device>('/devices', {
    method: 'POST',
    body: JSON.stringify(device),
  })
}