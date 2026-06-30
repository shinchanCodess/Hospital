import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import api from '../api'

type Patient = {
  profile_id: string
  full_name: string
  phone: string
  gender: string | null
  dob: string | null
  relation: string
}

type Appointment = {
  id: string
  slot_start_at: string
  slot_end_at: string
  status: string
  source: string
  doctor_id: string
}

const STATUS_COLORS: Record<string, string> = {
  booked:     'bg-blue-100 text-blue-700',
  checked_in: 'bg-yellow-100 text-yellow-700',
  completed:  'bg-green-100 text-green-700',
  cancelled:  'bg-red-100 text-red-700',
  no_show:    'bg-gray-100 text-gray-500',
}

type SearchParams = { type: 'phone' | 'name'; q: string; hospitalId: string }

export default function Patients() {
  const [query, setQuery] = useState('')
  const [searchType, setSearchType] = useState<'phone' | 'name'>('phone')
  const [searchParams, setSearchParams] = useState<SearchParams | null>(null)
  const [selected, setSelected] = useState<Patient | null>(null)

  const { data: hospitals = [] } = useQuery({
    queryKey: ['hospitals'],
    queryFn: () => api.get('/api/v1/hospitals').then(r => r.data),
  })
  const hospitalId = hospitals[0]?.id ?? ''

  // Search patients — only fires when searchParams is set (form submitted)
  const { data: patients = [], isFetching } = useQuery<Patient[]>({
    queryKey: ['patients-search', searchParams],
    queryFn: () => {
      const params = new URLSearchParams({ hospital_id: searchParams!.hospitalId })
      if (searchParams!.type === 'phone') params.set('phone', searchParams!.q)
      else params.set('name', searchParams!.q)
      return api.get(`/api/v1/patients?${params}`).then(r => r.data)
    },
    enabled: !!searchParams,
  })

  // Appointment history for selected patient
  const { data: appointments = [], isLoading: loadingHistory } = useQuery<Appointment[]>({
    queryKey: ['patient-appointments', selected?.profile_id],
    queryFn: () =>
      api.get(`/api/v1/appointments?patient_profile_id=${selected!.profile_id}`)
         .then(r => r.data),
    enabled: !!selected,
  })

  function handleSearch(e: React.FormEvent) {
    e.preventDefault()
    setSelected(null)
    setSearchParams({ type: searchType, q: query, hospitalId })
  }

  function formatDate(iso: string) {
    return new Date(iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
  }

  function formatTime(iso: string) {
    return new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  }

  function calcAge(dob: string) {
    const diff = Date.now() - new Date(dob).getTime()
    return Math.floor(diff / (1000 * 60 * 60 * 24 * 365.25))
  }

  return (
    <div>
      <h2 className="text-xl font-bold text-gray-800 mb-6">Patient Records</h2>

      <div className="flex gap-4">
        {/* Left panel — search + results */}
        <div className="w-72 shrink-0">
          <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-4">
            <form onSubmit={handleSearch} className="space-y-3">
              {/* Search type toggle */}
              <div className="flex rounded-lg border border-gray-200 overflow-hidden text-sm">
                <button
                  type="button"
                  onClick={() => { setSearchType('phone'); setSearchParams(null) }}
                  className={`flex-1 py-1.5 ${searchType === 'phone' ? 'bg-blue-600 text-white' : 'text-gray-600 hover:bg-gray-50'}`}
                >
                  Phone
                </button>
                <button
                  type="button"
                  onClick={() => { setSearchType('name'); setSearchParams(null) }}
                  className={`flex-1 py-1.5 ${searchType === 'name' ? 'bg-blue-600 text-white' : 'text-gray-600 hover:bg-gray-50'}`}
                >
                  Name
                </button>
              </div>

              <input
                type={searchType === 'phone' ? 'tel' : 'text'}
                value={query}
                onChange={e => { setQuery(e.target.value); setSearchParams(null) }}
                placeholder={searchType === 'phone' ? '9876543210' : 'Patient name'}
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                required
              />

              <button
                type="submit"
                disabled={isFetching || !hospitalId || !query.trim()}
                className="w-full py-2 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700 disabled:opacity-50"
              >
                {isFetching ? 'Searching...' : 'Search'}
              </button>
            </form>
          </div>

          {/* Search results */}
          {searchParams && (
            <div className="mt-3 space-y-1">
              {patients.length === 0 ? (
                <p className="text-sm text-gray-400 px-1">No patients found.</p>
              ) : (
                patients.map(p => (
                  <button
                    key={p.profile_id}
                    onClick={() => setSelected(p)}
                    className={`w-full text-left px-4 py-3 rounded-xl border transition-colors ${
                      selected?.profile_id === p.profile_id
                        ? 'bg-blue-50 border-blue-300'
                        : 'bg-white border-gray-200 hover:border-blue-200'
                    }`}
                  >
                    <p className="font-medium text-sm text-gray-800">{p.full_name}</p>
                    <p className="text-xs text-gray-400 mt-0.5">{p.phone}</p>
                  </button>
                ))
              )}
            </div>
          )}
        </div>

        {/* Right panel — patient detail + history */}
        {selected ? (
          <div className="flex-1 space-y-4">
            {/* Profile card */}
            <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
              <div className="flex items-start gap-4">
                <div className="w-12 h-12 rounded-full bg-blue-100 flex items-center justify-center text-blue-600 font-bold text-lg shrink-0">
                  {selected.full_name[0].toUpperCase()}
                </div>
                <div className="flex-1">
                  <h3 className="font-semibold text-gray-800 text-base">{selected.full_name}</h3>
                  <p className="text-sm text-gray-500 mt-0.5">{selected.phone}</p>
                </div>
              </div>

              <div className="grid grid-cols-3 gap-4 mt-4 pt-4 border-t border-gray-100 text-sm">
                <Detail label="Gender"   value={selected.gender ?? '—'} />
                <Detail label="Age"      value={selected.dob ? `${calcAge(selected.dob)} yrs` : '—'} />
                <Detail label="Relation" value={selected.relation} />
              </div>
            </div>

            {/* Appointment history */}
            <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
              <div className="px-4 py-3 border-b border-gray-100">
                <h3 className="font-semibold text-gray-700 text-sm">Appointment History</h3>
              </div>

              {loadingHistory ? (
                <p className="text-sm text-gray-400 p-4">Loading...</p>
              ) : appointments.length === 0 ? (
                <p className="text-sm text-gray-400 p-4">No appointments found.</p>
              ) : (
                <table className="w-full text-sm">
                  <thead className="bg-gray-50 border-b border-gray-100">
                    <tr>
                      <th className="text-left px-4 py-2.5 text-gray-500 font-medium">Date</th>
                      <th className="text-left px-4 py-2.5 text-gray-500 font-medium">Time</th>
                      <th className="text-left px-4 py-2.5 text-gray-500 font-medium">Status</th>
                      <th className="text-left px-4 py-2.5 text-gray-500 font-medium">Source</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-50">
                    {appointments.map(a => (
                      <tr key={a.id} className="hover:bg-gray-50">
                        <td className="px-4 py-3 text-gray-700">{formatDate(a.slot_start_at)}</td>
                        <td className="px-4 py-3 text-gray-500">
                          {formatTime(a.slot_start_at)} – {formatTime(a.slot_end_at)}
                        </td>
                        <td className="px-4 py-3">
                          <span className={`px-2 py-1 rounded-full text-xs font-medium ${STATUS_COLORS[a.status] ?? 'bg-gray-100'}`}>
                            {a.status.replace('_', ' ')}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-gray-500 capitalize">
                          {a.source.replace('_', ' ')}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </div>
        ) : (
          <div className="flex-1 flex items-center justify-center text-gray-400 text-sm">
            Search for a patient and select them to view their profile and history.
          </div>
        )}
      </div>
    </div>
  )
}

function Detail({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-xs text-gray-400">{label}</p>
      <p className="font-medium text-gray-700 mt-0.5 capitalize">{value}</p>
    </div>
  )
}
