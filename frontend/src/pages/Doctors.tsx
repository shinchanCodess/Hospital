import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import api from '../api'

type Doctor = {
  id: string
  full_name: string
  qualifications: string | null
  consultation_fee: number | null
  default_slot_minutes: number
  active: boolean
  department_id: string
}

type Department = { id: string; name: string }

const EMPTY_FORM = {
  full_name: '',
  qualifications: '',
  consultation_fee: '',
  default_slot_minutes: '15',
}

export default function Doctors() {
  const queryClient = useQueryClient()
  const [showForm, setShowForm] = useState(false)
  const [editing, setEditing] = useState<Doctor | null>(null)
  const [form, setForm] = useState(EMPTY_FORM)

  // Fetch hospital (to get hospital_id and department_id)
  const { data: hospitals = [] } = useQuery({
    queryKey: ['hospitals'],
    queryFn: () => api.get('/api/v1/hospitals').then(r => r.data),
  })
  const hospitalId = hospitals[0]?.id ?? ''

  const { data: departments = [] } = useQuery<Department[]>({
    queryKey: ['departments', hospitalId],
    queryFn: () => api.get(`/api/v1/departments?hospital_id=${hospitalId}`).then(r => r.data),
    enabled: !!hospitalId,
  })
  const departmentId = departments[0]?.id ?? ''

  const { data: doctors = [], isLoading } = useQuery<Doctor[]>({
    queryKey: ['doctors'],
    queryFn: () => api.get('/api/v1/doctors').then(r => r.data),
  })

  const createDoctor = useMutation({
    mutationFn: () => api.post('/api/v1/doctors', {
      hospital_id: hospitalId,
      department_id: departmentId,
      full_name: form.full_name,
      qualifications: form.qualifications || null,
      consultation_fee: form.consultation_fee ? Number(form.consultation_fee) : null,
      default_slot_minutes: Number(form.default_slot_minutes),
    }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['doctors'] })
      closeForm()
    },
  })

  const updateDoctor = useMutation({
    mutationFn: () => api.patch(`/api/v1/doctors/${editing!.id}`, {
      full_name: form.full_name,
      qualifications: form.qualifications || null,
      consultation_fee: form.consultation_fee ? Number(form.consultation_fee) : null,
      default_slot_minutes: Number(form.default_slot_minutes),
    }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['doctors'] })
      closeForm()
    },
  })

  const toggleActive = useMutation({
    mutationFn: (doctor: Doctor) =>
      api.patch(`/api/v1/doctors/${doctor.id}`, { active: !doctor.active }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['doctors'] }),
  })

  function openAdd() {
    setEditing(null)
    setForm(EMPTY_FORM)
    setShowForm(true)
  }

  function openEdit(doctor: Doctor) {
    setEditing(doctor)
    setForm({
      full_name: doctor.full_name,
      qualifications: doctor.qualifications ?? '',
      consultation_fee: doctor.consultation_fee?.toString() ?? '',
      default_slot_minutes: doctor.default_slot_minutes.toString(),
    })
    setShowForm(true)
  }

  function closeForm() {
    setShowForm(false)
    setEditing(null)
    setForm(EMPTY_FORM)
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    editing ? updateDoctor.mutate() : createDoctor.mutate()
  }

  const isSaving = createDoctor.isPending || updateDoctor.isPending

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-xl font-bold text-gray-800">Doctors</h2>
        <button
          onClick={openAdd}
          className="px-4 py-2 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700"
        >
          + Add Doctor
        </button>
      </div>

      {isLoading ? (
        <p className="text-gray-400 text-sm">Loading...</p>
      ) : doctors.length === 0 ? (
        <p className="text-gray-400 text-sm">No doctors yet. Add one to get started.</p>
      ) : (
        <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 border-b border-gray-200">
              <tr>
                <th className="text-left px-4 py-3 text-gray-500 font-medium">Name</th>
                <th className="text-left px-4 py-3 text-gray-500 font-medium">Qualifications</th>
                <th className="text-left px-4 py-3 text-gray-500 font-medium">Fee</th>
                <th className="text-left px-4 py-3 text-gray-500 font-medium">Slot</th>
                <th className="text-left px-4 py-3 text-gray-500 font-medium">Status</th>
                <th className="px-4 py-3"></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {doctors.map(doctor => (
                <tr key={doctor.id} className={`hover:bg-gray-50 ${!doctor.active ? 'opacity-50' : ''}`}>
                  <td className="px-4 py-3 font-medium text-gray-800">{doctor.full_name}</td>
                  <td className="px-4 py-3 text-gray-500">{doctor.qualifications ?? '—'}</td>
                  <td className="px-4 py-3 text-gray-700">
                    {doctor.consultation_fee ? `₹${doctor.consultation_fee}` : '—'}
                  </td>
                  <td className="px-4 py-3 text-gray-500">{doctor.default_slot_minutes} min</td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-1 rounded-full text-xs font-medium ${doctor.active ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-500'}`}>
                      {doctor.active ? 'Active' : 'Inactive'}
                    </span>
                  </td>
                  <td className="px-4 py-3 flex gap-2 justify-end">
                    <button
                      onClick={() => openEdit(doctor)}
                      className="px-3 py-1 text-xs border border-gray-200 rounded-lg text-gray-600 hover:bg-gray-100"
                    >
                      Edit
                    </button>
                    <button
                      onClick={() => toggleActive.mutate(doctor)}
                      className={`px-3 py-1 text-xs rounded-lg ${
                        doctor.active
                          ? 'bg-red-50 text-red-600 hover:bg-red-100'
                          : 'bg-green-50 text-green-600 hover:bg-green-100'
                      }`}
                    >
                      {doctor.active ? 'Deactivate' : 'Activate'}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Slide-in form panel */}
      {showForm && (
        <div className="fixed inset-0 z-40 flex">
          {/* Backdrop */}
          <div className="flex-1 bg-black/30" onClick={closeForm} />

          {/* Panel */}
          <div className="w-96 bg-white shadow-xl flex flex-col">
            <div className="px-6 py-4 border-b border-gray-200 flex items-center justify-between">
              <h3 className="font-semibold text-gray-800">
                {editing ? 'Edit Doctor' : 'Add Doctor'}
              </h3>
              <button onClick={closeForm} className="text-gray-400 hover:text-gray-600 text-xl">✕</button>
            </div>

            <form onSubmit={handleSubmit} className="flex-1 overflow-auto p-6 space-y-4">
              <Field
                label="Full name"
                required
                value={form.full_name}
                onChange={v => setForm(f => ({ ...f, full_name: v }))}
                placeholder="Dr. Mehta"
              />
              <Field
                label="Qualifications"
                value={form.qualifications}
                onChange={v => setForm(f => ({ ...f, qualifications: v }))}
                placeholder="MBBS, MD"
              />
              <Field
                label="Consultation fee (₹)"
                type="number"
                value={form.consultation_fee}
                onChange={v => setForm(f => ({ ...f, consultation_fee: v }))}
                placeholder="600"
              />
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Slot duration
                </label>
                <select
                  value={form.default_slot_minutes}
                  onChange={e => setForm(f => ({ ...f, default_slot_minutes: e.target.value }))}
                  className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  <option value="10">10 minutes</option>
                  <option value="15">15 minutes</option>
                  <option value="20">20 minutes</option>
                  <option value="30">30 minutes</option>
                </select>
              </div>

              {(createDoctor.isError || updateDoctor.isError) && (
                <p className="text-sm text-red-500">Something went wrong. Please try again.</p>
              )}

              <div className="flex gap-3 pt-2">
                <button
                  type="button"
                  onClick={closeForm}
                  className="flex-1 py-2 border border-gray-300 text-sm rounded-lg text-gray-600 hover:bg-gray-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSaving}
                  className="flex-1 py-2 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700 disabled:opacity-50"
                >
                  {isSaving ? 'Saving...' : editing ? 'Save changes' : 'Add doctor'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}

function Field({
  label, value, onChange, placeholder, type = 'text', required = false,
}: {
  label: string
  value: string
  onChange: (v: string) => void
  placeholder?: string
  type?: string
  required?: boolean
}) {
  return (
    <div>
      <label className="block text-sm font-medium text-gray-700 mb-1">{label}</label>
      <input
        type={type}
        value={value}
        onChange={e => onChange(e.target.value)}
        placeholder={placeholder}
        required={required}
        className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
      />
    </div>
  )
}
