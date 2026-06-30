import { Routes, Route, Navigate } from 'react-router-dom'
import Login from './pages/Login'
import Appointments from './pages/Appointments'
import NewAppointment from './pages/NewAppointment'
import Doctors from './pages/Doctors'
import Schedules from './pages/Schedules'
import Patients from './pages/Patients'
import Reports from './pages/Reports'
import Layout from './components/Layout'

// Guard: redirect to /login if not logged in
function PrivateRoute({ children }: { children: React.ReactNode }) {
  const token = localStorage.getItem('access_token')
  return token ? <>{children}</> : <Navigate to="/login" replace />
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />

      {/* All pages below require login */}
      <Route
        path="/*"
        element={
          <PrivateRoute>
            <Layout>
              <Routes>
                <Route path="/appointments" element={<Appointments />} />
                <Route path="/new-appointment" element={<NewAppointment />} />
                <Route path="/doctors" element={<Doctors />} />
                <Route path="/schedules" element={<Schedules />} />
                <Route path="/patients" element={<Patients />} />
                <Route path="/reports" element={<Reports />} />
                <Route path="*" element={<Navigate to="/appointments" replace />} />
              </Routes>
            </Layout>
          </PrivateRoute>
        }
      />
    </Routes>
  )
}
