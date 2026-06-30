import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import api from '../api'

type Appointment = {
  id: string
  doctor_id: string
  slot_start_at: string
  status: string
  source: string
}

type Doctor = { id: string; full_name: string }

function todayISO() {
  return new Date().toISOString().split('T')[0]
}

function addDays(iso: string, n: number) {
  const d = new Date(iso)
  d.setDate(d.getDate() + n)
  return d.toISOString().split('T')[0]
}

const PRESETS = [
  { label: 'Today',        from: todayISO(),           to: todayISO() },
  { label: 'Yesterday',    from: addDays(todayISO(),-1), to: addDays(todayISO(),-1) },
  { label: 'Last 7 days',  from: addDays(todayISO(),-6), to: todayISO() },
  { label: 'Last 30 days', from: addDays(todayISO(),-29), to: todayISO() },
]

const STATUS_COLORS: Record<string, string> = {
  booked:     'bg-blue-100 text-blue-700',
  checked_in: 'bg-yellow-100 text-yellow-700',
  completed:  'bg-green-100 text-green-700',
  cancelled:  'bg-red-100 text-red-700',
  no_show:    'bg-gray-100 text-gray-500',
}

export default function Reports() {
  const [from, setFrom] = useState(todayISO())
  const [to, setTo]     = useState(todayISO())
  const [activePreset, setActivePreset] = useState('Today')

  const { data: doctors = [] } = useQuery<Doctor[]>({
    queryKey: ['doctors'],
    queryFn: () => api.get('/api/v1/doctors').then(r => r.data),
  })

  const { data: appointments = [], isFetching } = useQuery<Appointment[]>({
    queryKey: ['report-appointments', from, to],
    queryFn: () =>
      api.get(`/api/v1/appointments?from_=${from}T00:00:00&to=${to}T23:59:59`).then(r => r.data),
  })

  function applyPreset(p: typeof PRESETS[0]) {
    setFrom(p.from)
    setTo(p.to)
    setActivePreset(p.label)
  }

  // ── Aggregate stats ──────────────────────────────────────────────
  const total      = appointments.length
  const completed  = appointments.filter(a => a.status === 'completed').length
  const cancelled  = appointments.filter(a => a.status === 'cancelled').length
  const no_show    = appointments.filter(a => a.status === 'no_show').length
  const booked     = appointments.filter(a => a.status === 'booked').length
  const checked_in = appointments.filter(a => a.status === 'checked_in').length
  const attended   = completed + checked_in  // seen the doctor
  const attendRate = total > 0 ? Math.round((attended / total) * 100) : 0

  // Per-doctor breakdown
  const doctorMap = new Map<string, { name: string; total: number; completed: number; cancelled: number; no_show: number }>()
  for (const d of doctors) {
    doctorMap.set(d.id, { name: d.full_name, total: 0, completed: 0, cancelled: 0, no_show: 0 })
  }
  for (const a of appointments) {
    const row = doctorMap.get(a.doctor_id)
    if (!row) continue
    row.total++
    if (a.status === 'completed') row.completed++
    if (a.status === 'cancelled') row.cancelled++
    if (a.status === 'no_show')   row.no_show++
  }
  const doctorRows = [...doctorMap.values()].filter(r => r.total > 0)

  // Source breakdown
  const sources: Record<string, number> = {}
  for (const a of appointments) {
    sources[a.source] = (sources[a.source] ?? 0) + 1
  }

  return (
    <div>
      <h2 className="text-xl font-bold text-gray-800 mb-6">Reports</h2>

      {/* Date range controls */}
      <div className="bg-white rounded-xl border border-gray-200 shadow-sm p-4 mb-6">
        <div className="flex flex-wrap items-end gap-4">
          {/* Presets */}
          <div className="flex gap-1.5">
            {PRESETS.map(p => (
              <button
                key={p.label}
                onClick={() => applyPreset(p)}
                className={`px-3 py-1.5 text-xs rounded-lg border transition-colors ${
                  activePreset === p.label
                    ? 'bg-blue-600 text-white border-blue-600'
                    : 'text-gray-600 border-gray-200 hover:border-blue-300'
                }`}
              >
                {p.label}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-2">
            <div>
              <label className="block text-xs text-gray-500 mb-1">From</label>
              <input
                type="date"
                value={from}
                max={to}
                onChange={e => { setFrom(e.target.value); setActivePreset('') }}
                className="border border-gray-300 rounded-lg px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
            <span className="text-gray-400 text-sm mt-4">–</span>
            <div>
              <label className="block text-xs text-gray-500 mb-1">To</label>
              <input
                type="date"
                value={to}
                min={from}
                onChange={e => { setTo(e.target.value); setActivePreset('') }}
                className="border border-gray-300 rounded-lg px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
          </div>

          {isFetching && <p className="text-xs text-gray-400 mt-4">Loading...</p>}
        </div>
      </div>

      {/* Summary cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <StatCard label="Total appointments" value={total}       color="blue" />
        <StatCard label="Completed"          value={completed}   color="green" />
        <StatCard label="Cancelled"          value={cancelled}   color="red" />
        <StatCard label="No-show"            value={no_show}     color="gray" />
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <StatCard label="Booked (upcoming)"  value={booked}      color="blue" />
        <StatCard label="Checked in"         value={checked_in}  color="yellow" />
        <StatCard label="Attendance rate"    value={`${attendRate}%`} color="green" />
        <SourceCard sources={sources} />
      </div>

      {/* Per-doctor breakdown */}
      {doctorRows.length > 0 && (
        <div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden mb-6">
          <div className="px-4 py-3 border-b border-gray-100">
            <h3 className="font-semibold text-gray-700 text-sm">By Doctor</h3>
          </div>
          <table className="w-full text-sm">
            <thead className="bg-gray-50 border-b border-gray-100">
              <tr>
                <th className="text-left px-4 py-2.5 text-gray-500 font-medium">Doctor</th>
                <th className="text-right px-4 py-2.5 text-gray-500 font-medium">Total</th>
                <th className="text-right px-4 py-2.5 text-gray-500 font-medium">Completed</th>
                <th className="text-right px-4 py-2.5 text-gray-500 font-medium">Cancelled</th>
                <th className="text-right px-4 py-2.5 text-gray-500 font-medium">No-show</th>
                <th className="text-right px-4 py-2.5 text-gray-500 font-medium">Done %</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-50">
              {doctorRows.map(r => (
                <tr key={r.name} className="hover:bg-gray-50">
                  <td className="px-4 py-3 font-medium text-gray-800">{r.name}</td>
                  <td className="px-4 py-3 text-right text-gray-700">{r.total}</td>
                  <td className="px-4 py-3 text-right text-green-600">{r.completed}</td>
                  <td className="px-4 py-3 text-right text-red-500">{r.cancelled}</td>
                  <td className="px-4 py-3 text-right text-gray-400">{r.no_show}</td>
                  <td className="px-4 py-3 text-right text-gray-600">
                    {r.total > 0 ? `${Math.round((r.completed / r.total) * 100)}%` : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* All appointments in range */}
      {appointments.length > 0 && (
        <div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden">
          <div className="px-4 py-3 border-b border-gray-100">
            <h3 className="font-semibold text-gray-700 text-sm">All Appointments</h3>
          </div>
          <table className="w-full text-sm">
            <thead className="bg-gray-50 border-b border-gray-100">
              <tr>
                <th className="text-left px-4 py-2.5 text-gray-500 font-medium">Date & Time</th>
                <th className="text-left px-4 py-2.5 text-gray-500 font-medium">Doctor</th>
                <th className="text-left px-4 py-2.5 text-gray-500 font-medium">Status</th>
                <th className="text-left px-4 py-2.5 text-gray-500 font-medium">Source</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-50">
              {appointments.map(a => {
                const d = doctors.find(d => d.id === a.doctor_id)
                const dt = new Date(a.slot_start_at)
                return (
                  <tr key={a.id} className="hover:bg-gray-50">
                    <td className="px-4 py-3 text-gray-700">
                      {dt.toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })}
                      {' '}
                      <span className="text-gray-400">
                        {dt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-gray-700">{d?.full_name ?? '—'}</td>
                    <td className="px-4 py-3">
                      <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${STATUS_COLORS[a.status] ?? ''}`}>
                        {a.status.replace('_', ' ')}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-gray-500 capitalize">
                      {a.source.replace('_', ' ')}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}

      {!isFetching && appointments.length === 0 && (
        <p className="text-sm text-gray-400">No appointments in this date range.</p>
      )}
    </div>
  )
}

function StatCard({ label, value, color }: { label: string; value: number | string; color: string }) {
  const colors: Record<string, string> = {
    blue:   'bg-blue-50 text-blue-700',
    green:  'bg-green-50 text-green-700',
    red:    'bg-red-50 text-red-700',
    gray:   'bg-gray-50 text-gray-500',
    yellow: 'bg-yellow-50 text-yellow-700',
  }
  return (
    <div className={`rounded-xl p-4 ${colors[color] ?? 'bg-gray-50'}`}>
      <p className="text-2xl font-bold">{value}</p>
      <p className="text-xs mt-1 opacity-80">{label}</p>
    </div>
  )
}

function SourceCard({ sources }: { sources: Record<string, number> }) {
  const entries = Object.entries(sources)
  return (
    <div className="bg-gray-50 rounded-xl p-4">
      <p className="text-xs text-gray-500 mb-2">Booking source</p>
      {entries.length === 0 ? (
        <p className="text-gray-400 text-xs">—</p>
      ) : (
        <div className="space-y-1">
          {entries.map(([src, count]) => (
            <div key={src} className="flex justify-between text-xs text-gray-700">
              <span className="capitalize">{src.replace('_', ' ')}</span>
              <span className="font-semibold">{count}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
