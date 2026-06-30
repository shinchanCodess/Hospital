import { useState, useEffect } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import api from '../api'

type Doctor = { id: string; full_name: string }

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

type DayEntry = {
  enabled: boolean
  start_time: string
  end_time: string
  slot_minutes: number
}

const DEFAULT_DAY: DayEntry = { enabled: false, start_time: '10:00', end_time: '13:00', slot_minutes: 15 }

function defaultWeek(): DayEntry[] {
  // Mon–Fri enabled by default, Sat–Sun off
  return DAYS.map((_, i) => ({ ...DEFAULT_DAY, enabled: i < 5 }))
}

export default function Schedules() {
  const queryClient = useQueryClient()
  const [doctorId, setDoctorId] = useState('')
  const [week, setWeek] = useState<DayEntry[]>(defaultWeek())

  // Block date form
  const [blockDate, setBlockDate] = useState('')
  const [blockReason, setBlockReason] = useState('')

  const { data: doctors = [] } = useQuery<Doctor[]>({
    queryKey: ['doctors'],
    queryFn: () => api.get('/api/v1/doctors').then(r => r.data),
  })

  // Reset week form when doctor changes
  useEffect(() => { setWeek(defaultWeek()) }, [doctorId])

  const saveSchedule = useMutation({
    mutationFn: () => {
      const entries = week
        .map((d, i) => ({ ...d, weekday: i }))
        .filter(d => d.enabled)
        .map(({ weekday, start_time, end_time, slot_minutes }) => ({
          weekday, start_time, end_time, slot_minutes,
        }))
      return api.put(`/api/v1/doctors/${doctorId}/schedule`, {
        effective_from: new Date().toISOString().split('T')[0],
        entries,
      })
    },
    onSuccess: () => setSavedBanner(true),
  })

  const blockDate_ = useMutation({
    mutationFn: () => api.post(`/api/v1/doctors/${doctorId}/schedule/overrides`, {
      date: blockDate,
      is_blocked: true,
      reason: blockReason || 'Leave',
    }),
    onSuccess: () => { setBlockDate(''); setBlockReason(''); setBlockedBanner(true) },
  })

  const emergencyLeave = useMutation({
    mutationFn: () => api.post(`/api/v1/doctors/${doctorId}/schedule/overrides`, {
      date: new Date().toISOString().split('T')[0],
      is_blocked: true,
      reason: 'Emergency leave',
    }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['appointments'] })
      setEmergencyBanner(true)
    },
  })

  const [savedBanner, setSavedBanner] = useState(false)
  const [blockedBanner, setBlockedBanner] = useState(false)
  const [emergencyBanner, setEmergencyBanner] = useState(false)

  function updateDay(i: number, field: keyof DayEntry, value: any) {
    setWeek(w => w.map((d, idx) => idx === i ? { ...d, [field]: value } : d))
  }

  const selectedDoctor = doctors.find((d: any) => d.id === doctorId)

  return (
    <div className="max-w-2xl">
      <h2 className="text-xl font-bold text-gray-800 mb-6">Schedule Management</h2>

      {/* Doctor selector */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-4 mb-6">
        <label className="block text-sm font-medium text-gray-700 mb-2">Select Doctor</label>
        <select
          value={doctorId}
          onChange={e => setDoctorId(e.target.value)}
          className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
        >
          <option value="">Choose a doctor...</option>
          {doctors.map((d: any) => (
            <option key={d.id} value={d.id}>{d.full_name}</option>
          ))}
        </select>
      </div>

      {!doctorId ? (
        <p className="text-gray-400 text-sm">Select a doctor above to manage their schedule.</p>
      ) : (
        <div className="space-y-6">

          {/* Emergency Leave — shown prominently at top */}
          <div className="bg-red-50 border border-red-200 rounded-xl p-4 flex items-center justify-between">
            <div>
              <p className="font-semibold text-red-700 text-sm">Emergency Leave</p>
              <p className="text-red-500 text-xs mt-0.5">
                Blocks all of {selectedDoctor?.full_name}'s remaining slots today
              </p>
            </div>
            <button
              onClick={() => {
                if (confirm(`Mark ${selectedDoctor?.full_name} unavailable for the rest of today?`)) {
                  emergencyLeave.mutate()
                }
              }}
              disabled={emergencyLeave.isPending}
              className="px-4 py-2 bg-red-600 text-white text-sm rounded-lg hover:bg-red-700 disabled:opacity-50 whitespace-nowrap"
            >
              {emergencyLeave.isPending ? 'Blocking...' : '🚨 Emergency Leave'}
            </button>
          </div>
          {emergencyBanner && (
            <Banner color="red" message={`Today's remaining slots blocked for ${selectedDoctor?.full_name}.`} onClose={() => setEmergencyBanner(false)} />
          )}

          {/* Weekly schedule */}
          <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
            <div className="px-4 py-3 border-b border-gray-100">
              <h3 className="font-semibold text-gray-700 text-sm">Weekly Schedule</h3>
              <p className="text-xs text-gray-400 mt-0.5">Toggle days on/off and set working hours</p>
            </div>

            <div className="divide-y divide-gray-50">
              {DAYS.map((day, i) => (
                <div
                  key={day}
                  className={`px-4 py-3 flex items-center gap-4 ${!week[i].enabled ? 'bg-gray-50' : ''}`}
                >
                  {/* Toggle */}
                  <button
                    onClick={() => updateDay(i, 'enabled', !week[i].enabled)}
                    className={`relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full transition-colors ${week[i].enabled ? 'bg-blue-600' : 'bg-gray-200'}`}
                  >
                    <span className={`inline-block h-4 w-4 mt-0.5 rounded-full bg-white shadow transition-transform ${week[i].enabled ? 'translate-x-4' : 'translate-x-0.5'}`} />
                  </button>

                  {/* Day name */}
                  <span className={`w-24 text-sm font-medium ${week[i].enabled ? 'text-gray-800' : 'text-gray-400'}`}>
                    {day}
                  </span>

                  {week[i].enabled ? (
                    <div className="flex items-center gap-2 flex-1">
                      <input
                        type="time"
                        value={week[i].start_time}
                        onChange={e => updateDay(i, 'start_time', e.target.value)}
                        className="border border-gray-300 rounded-lg px-2 py-1 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                      />
                      <span className="text-gray-400 text-sm">to</span>
                      <input
                        type="time"
                        value={week[i].end_time}
                        onChange={e => updateDay(i, 'end_time', e.target.value)}
                        className="border border-gray-300 rounded-lg px-2 py-1 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                      />
                      <select
                        value={week[i].slot_minutes}
                        onChange={e => updateDay(i, 'slot_minutes', Number(e.target.value))}
                        className="border border-gray-300 rounded-lg px-2 py-1 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                      >
                        <option value={10}>10 min</option>
                        <option value={15}>15 min</option>
                        <option value={20}>20 min</option>
                        <option value={30}>30 min</option>
                      </select>
                    </div>
                  ) : (
                    <span className="text-sm text-gray-400">Day off</span>
                  )}
                </div>
              ))}
            </div>

            <div className="px-4 py-3 border-t border-gray-100 flex items-center justify-between">
              {savedBanner
                ? <Banner inline color="green" message="Schedule saved!" onClose={() => setSavedBanner(false)} />
                : <span />
              }
              <button
                onClick={() => saveSchedule.mutate()}
                disabled={saveSchedule.isPending}
                className="px-4 py-2 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700 disabled:opacity-50"
              >
                {saveSchedule.isPending ? 'Saving...' : 'Save schedule'}
              </button>
            </div>
          </div>

          {/* Block a specific date */}
          <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-4">
            <h3 className="font-semibold text-gray-700 text-sm mb-1">Block a Date</h3>
            <p className="text-xs text-gray-400 mb-4">Use for planned leave, holidays, or training days</p>

            <div className="flex gap-3 items-end">
              <div className="flex-1">
                <label className="block text-xs font-medium text-gray-600 mb-1">Date</label>
                <input
                  type="date"
                  value={blockDate}
                  onChange={e => setBlockDate(e.target.value)}
                  className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
              <div className="flex-1">
                <label className="block text-xs font-medium text-gray-600 mb-1">Reason (optional)</label>
                <input
                  type="text"
                  value={blockReason}
                  onChange={e => setBlockReason(e.target.value)}
                  placeholder="e.g. Conference"
                  className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
              <button
                onClick={() => blockDate_.mutate()}
                disabled={!blockDate || blockDate_.isPending}
                className="px-4 py-2 bg-gray-800 text-white text-sm rounded-lg hover:bg-gray-900 disabled:opacity-50 whitespace-nowrap"
              >
                {blockDate_.isPending ? 'Blocking...' : 'Block date'}
              </button>
            </div>

            {blockedBanner && (
              <div className="mt-3">
                <Banner inline color="green" message="Date blocked successfully." onClose={() => setBlockedBanner(false)} />
              </div>
            )}
          </div>

        </div>
      )}
    </div>
  )
}

function Banner({
  color, message, onClose, inline = false,
}: {
  color: 'green' | 'red'
  message: string
  onClose: () => void
  inline?: boolean
}) {
  const colors = {
    green: 'bg-green-50 text-green-700 border-green-200',
    red: 'bg-red-50 text-red-700 border-red-200',
  }
  return (
    <div className={`flex items-center gap-2 px-3 py-2 rounded-lg border text-sm ${colors[color]} ${inline ? '' : 'w-full'}`}>
      <span className="flex-1">{message}</span>
      <button onClick={onClose} className="opacity-60 hover:opacity-100">✕</button>
    </div>
  )
}
