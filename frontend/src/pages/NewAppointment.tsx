import { useState } from 'react'
import { useQuery, useMutation } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import api from '../api'

// Steps in the booking flow
type Step = 'patient' | 'slot' | 'confirm'

export default function NewAppointment() {
  const navigate = useNavigate()
  const [step, setStep] = useState<Step>('patient')

  // Patient search
  const [phone, setPhone] = useState('')
  const [searched, setSearched] = useState(false)
  const [selectedProfile, setSelectedProfile] = useState<any>(null)

  // New patient form (shown when phone not found)
  const [newName, setNewName] = useState('')
  const [newGender, setNewGender] = useState('')

  // Slot selection
  const [doctorId, setDoctorId] = useState('')
  const [date, setDate] = useState('')
  const [selectedSlot, setSelectedSlot] = useState<any>(null)

  // Fetch hospital ID (first hospital in the system)
  const { data: hospitals = [] } = useQuery({
    queryKey: ['hospitals'],
    queryFn: () => api.get('/api/v1/hospitals').then(r => r.data),
  })
  const hospitalId = hospitals[0]?.id ?? ''

  // Search patient by phone
  const { data: foundPatients = [], refetch: searchPatient, isFetching: searching } = useQuery({
    queryKey: ['patients-search', phone],
    queryFn: () => api.get(`/api/v1/patients?phone=${phone}&hospital_id=${hospitalId}`).then(r => r.data),
    enabled: false,
  })

  // Create new patient
  const createPatient = useMutation({
    mutationFn: () => api.post('/api/v1/patients', {
      hospital_id: hospitalId,
      phone,
      full_name: newName,
      gender: newGender || undefined,
    }).then(r => r.data),
    onSuccess: (data) => {
      setSelectedProfile(data)
      setStep('slot')
    },
  })

  // Doctors list
  const { data: doctors = [] } = useQuery({
    queryKey: ['doctors'],
    queryFn: () => api.get('/api/v1/doctors').then(r => r.data),
    enabled: step === 'slot',
  })

  // Available slots
  const { data: slots = [], isLoading: loadingSlots } = useQuery({
    queryKey: ['slots', doctorId, date],
    queryFn: () => api.get(`/api/v1/doctors/${doctorId}/slots?date=${date}`).then(r => r.data),
    enabled: !!doctorId && !!date,
  })

  // Book appointment
  const bookAppointment = useMutation({
    mutationFn: () => api.post('/api/v1/appointments', {
      hospital_id: hospitalId,
      doctor_id: doctorId,
      patient_profile_id: selectedProfile.profile_id,
      slot_start_at: selectedSlot.slot_start_at,
      source: 'walk_in',
    }),
    onSuccess: () => navigate('/appointments'),
  })

  function handlePhoneSearch(e: React.FormEvent) {
    e.preventDefault()
    setSearched(true)
    setSelectedProfile(null)
    searchPatient()
  }

  function formatTime(iso: string) {
    return new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  }

  // ── Step 1: Patient ──────────────────────────────────────────────────────
  if (step === 'patient') {
    return (
      <div className="max-w-lg">
        <h2 className="text-xl font-bold text-gray-800 mb-6">New Appointment</h2>

        {/* Step indicator */}
        <StepBar current={1} />

        <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6 mt-6">
          <h3 className="font-semibold text-gray-700 mb-4">Find Patient</h3>

          <form onSubmit={handlePhoneSearch} className="flex gap-2 mb-4">
            <input
              type="tel"
              value={phone}
              onChange={e => { setPhone(e.target.value); setSearched(false) }}
              placeholder="Phone number"
              className="flex-1 border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              required
            />
            <button
              type="submit"
              disabled={searching || !hospitalId}
              className="px-4 py-2 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700 disabled:opacity-50"
            >
              Search
            </button>
          </form>

          {/* Existing patients found */}
          {searched && foundPatients.length > 0 && (
            <div className="space-y-2">
              <p className="text-sm text-gray-500 mb-2">Select patient:</p>
              {foundPatients.map((p: any) => (
                <button
                  key={p.profile_id}
                  onClick={() => { setSelectedProfile(p); setStep('slot') }}
                  className="w-full text-left px-4 py-3 border border-gray-200 rounded-lg hover:border-blue-400 hover:bg-blue-50 transition-colors"
                >
                  <p className="font-medium text-gray-800">{p.full_name}</p>
                  <p className="text-xs text-gray-400">{phone} · {p.relation}</p>
                </button>
              ))}
            </div>
          )}

          {/* No patient found — show create form */}
          {searched && foundPatients.length === 0 && (
            <div className="border-t border-gray-100 pt-4 mt-2">
              <p className="text-sm text-orange-600 mb-4">No patient found for this number. Fill in details to register:</p>
              <div className="space-y-3">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Full name</label>
                  <input
                    value={newName}
                    onChange={e => setNewName(e.target.value)}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                    placeholder="Patient full name"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Gender</label>
                  <select
                    value={newGender}
                    onChange={e => setNewGender(e.target.value)}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                  >
                    <option value="">Select</option>
                    <option value="male">Male</option>
                    <option value="female">Female</option>
                    <option value="other">Other</option>
                  </select>
                </div>
                <button
                  onClick={() => createPatient.mutate()}
                  disabled={!newName || createPatient.isPending}
                  className="w-full py-2 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700 disabled:opacity-50"
                >
                  {createPatient.isPending ? 'Registering...' : 'Register & Continue'}
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    )
  }

  // ── Step 2: Pick doctor, date, slot ──────────────────────────────────────
  if (step === 'slot') {
    return (
      <div className="max-w-lg">
        <h2 className="text-xl font-bold text-gray-800 mb-6">New Appointment</h2>
        <StepBar current={2} />

        <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6 mt-6 space-y-4">
          <div className="flex items-center gap-2 text-sm text-gray-600 bg-gray-50 px-3 py-2 rounded-lg">
            <span>👤</span>
            <span className="font-medium">{selectedProfile?.full_name}</span>
            <span className="text-gray-400">· {phone}</span>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Doctor</label>
            <select
              value={doctorId}
              onChange={e => { setDoctorId(e.target.value); setSelectedSlot(null) }}
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">Select doctor</option>
              {doctors.map((d: any) => (
                <option key={d.id} value={d.id}>
                  {d.full_name} {d.consultation_fee ? `— ₹${d.consultation_fee}` : ''}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Date</label>
            <input
              type="date"
              value={date}
              min={new Date().toISOString().split('T')[0]}
              onChange={e => { setDate(e.target.value); setSelectedSlot(null) }}
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>

          {doctorId && date && (
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">Available slots</label>
              {loadingSlots ? (
                <p className="text-sm text-gray-400">Loading slots...</p>
              ) : slots.length === 0 ? (
                <p className="text-sm text-orange-500">No slots available for this date.</p>
              ) : (
                <div className="grid grid-cols-3 gap-2">
                  {slots.map((s: any) => (
                    <button
                      key={s.slot_start_at}
                      onClick={() => setSelectedSlot(s)}
                      className={`py-2 text-sm rounded-lg border transition-colors ${
                        selectedSlot?.slot_start_at === s.slot_start_at
                          ? 'bg-blue-600 text-white border-blue-600'
                          : 'border-gray-200 text-gray-700 hover:border-blue-400'
                      }`}
                    >
                      {formatTime(s.slot_start_at)}
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}

          <div className="flex gap-3 pt-2">
            <button
              onClick={() => setStep('patient')}
              className="px-4 py-2 border border-gray-300 text-sm rounded-lg text-gray-600 hover:bg-gray-50"
            >
              Back
            </button>
            <button
              onClick={() => setStep('confirm')}
              disabled={!selectedSlot}
              className="flex-1 py-2 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700 disabled:opacity-50"
            >
              Continue
            </button>
          </div>
        </div>
      </div>
    )
  }

  // ── Step 3: Confirm ───────────────────────────────────────────────────────
  const doctor = doctors.find((d: any) => d.id === doctorId)

  return (
    <div className="max-w-lg">
      <h2 className="text-xl font-bold text-gray-800 mb-6">New Appointment</h2>
      <StepBar current={3} />

      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6 mt-6 space-y-4">
        <h3 className="font-semibold text-gray-700">Confirm Booking</h3>

        <div className="space-y-3 text-sm">
          <Row label="Patient"  value={selectedProfile?.full_name} />
          <Row label="Phone"    value={phone} />
          <Row label="Doctor"   value={doctor?.full_name} />
          <Row label="Date"     value={new Date(date).toDateString()} />
          <Row label="Time"     value={`${formatTime(selectedSlot.slot_start_at)} – ${formatTime(selectedSlot.slot_end_at)}`} />
          {doctor?.consultation_fee && <Row label="Fee" value={`₹${doctor.consultation_fee}`} />}
        </div>

        {bookAppointment.isError && (
          <p className="text-sm text-red-500">
            This slot was just taken. Please go back and pick another time.
          </p>
        )}

        <div className="flex gap-3 pt-2">
          <button
            onClick={() => setStep('slot')}
            className="px-4 py-2 border border-gray-300 text-sm rounded-lg text-gray-600 hover:bg-gray-50"
          >
            Back
          </button>
          <button
            onClick={() => bookAppointment.mutate()}
            disabled={bookAppointment.isPending}
            className="flex-1 py-2 bg-green-600 text-white text-sm rounded-lg hover:bg-green-700 disabled:opacity-50"
          >
            {bookAppointment.isPending ? 'Booking...' : '✓ Confirm Booking'}
          </button>
        </div>
      </div>
    </div>
  )
}

function StepBar({ current }: { current: number }) {
  const steps = ['Patient', 'Slot', 'Confirm']
  return (
    <div className="flex items-center gap-2">
      {steps.map((label, i) => (
        <div key={label} className="flex items-center gap-2">
          <div className={`flex items-center gap-1.5 text-sm ${i + 1 === current ? 'text-blue-600 font-medium' : i + 1 < current ? 'text-green-600' : 'text-gray-400'}`}>
            <span className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold ${i + 1 === current ? 'bg-blue-600 text-white' : i + 1 < current ? 'bg-green-600 text-white' : 'bg-gray-200 text-gray-500'}`}>
              {i + 1 < current ? '✓' : i + 1}
            </span>
            {label}
          </div>
          {i < steps.length - 1 && <div className="w-8 h-px bg-gray-200" />}
        </div>
      ))}
    </div>
  )
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between">
      <span className="text-gray-500">{label}</span>
      <span className="font-medium text-gray-800">{value}</span>
    </div>
  )
}
