import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import api from '../api'

const STATUS_COLORS: Record<string, string> = {
  booked:     'bg-blue-100 text-blue-700',
  checked_in: 'bg-yellow-100 text-yellow-700',
  completed:  'bg-green-100 text-green-700',
  cancelled:  'bg-red-100 text-red-700',
  no_show:    'bg-gray-100 text-gray-500',
}

function today() {
  return new Date().toISOString().split('T')[0]
}

export default function Appointments() {
  const [date, setDate] = useState(today())
  const queryClient = useQueryClient()

  const { data: appointments = [], isLoading } = useQuery({
    queryKey: ['appointments', date],
    queryFn: () =>
      api.get(`/api/v1/appointments?from=${date}T00:00:00&to=${date}T23:59:59`)
         .then(r => r.data),
  })

  const checkIn = useMutation({
    mutationFn: (id: string) => api.post(`/api/v1/appointments/${id}/check-in`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['appointments', date] }),
  })

  const complete = useMutation({
    mutationFn: (id: string) => api.post(`/api/v1/appointments/${id}/complete`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['appointments', date] }),
  })

  const cancel = useMutation({
    mutationFn: (id: string) => api.post(`/api/v1/appointments/${id}/cancel`, { reason: 'Cancelled by staff' }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['appointments', date] }),
  })

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-xl font-bold text-gray-800">Appointments</h2>
        <input
          type="date"
          value={date}
          onChange={e => setDate(e.target.value)}
          className="border border-gray-300 rounded-lg px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
        />
      </div>

      {isLoading ? (
        <p className="text-gray-400 text-sm">Loading...</p>
      ) : appointments.length === 0 ? (
        <p className="text-gray-400 text-sm">No appointments for this date.</p>
      ) : (
        <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 border-b border-gray-200">
              <tr>
                <th className="text-left px-4 py-3 text-gray-500 font-medium">Time</th>
                <th className="text-left px-4 py-3 text-gray-500 font-medium">Status</th>
                <th className="text-left px-4 py-3 text-gray-500 font-medium">Source</th>
                <th className="px-4 py-3"></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {appointments.map((appt: any) => (
                <tr key={appt.id} className="hover:bg-gray-50">
                  <td className="px-4 py-3 font-medium text-gray-800">
                    {new Date(appt.slot_start_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                    {' – '}
                    {new Date(appt.slot_end_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                  </td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-1 rounded-full text-xs font-medium ${STATUS_COLORS[appt.status] ?? 'bg-gray-100'}`}>
                      {appt.status.replace('_', ' ')}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-gray-500 capitalize">{appt.source.replace('_', ' ')}</td>
                  <td className="px-4 py-3 flex gap-2 justify-end">
                    {appt.status === 'booked' && (
                      <button
                        onClick={() => checkIn.mutate(appt.id)}
                        className="px-3 py-1 bg-yellow-500 text-white text-xs rounded-lg hover:bg-yellow-600"
                      >
                        Check in
                      </button>
                    )}
                    {appt.status === 'checked_in' && (
                      <button
                        onClick={() => complete.mutate(appt.id)}
                        className="px-3 py-1 bg-green-600 text-white text-xs rounded-lg hover:bg-green-700"
                      >
                        Complete
                      </button>
                    )}
                    {['booked', 'checked_in'].includes(appt.status) && (
                      <button
                        onClick={() => {
                          if (confirm('Cancel this appointment?')) cancel.mutate(appt.id)
                        }}
                        className="px-3 py-1 bg-red-500 text-white text-xs rounded-lg hover:bg-red-600"
                      >
                        Cancel
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
