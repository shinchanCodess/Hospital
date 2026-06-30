import { NavLink, useNavigate } from 'react-router-dom'

// The sidebar that appears on every page after login
const navItems = [
  { to: '/appointments', label: '📅 Appointments' },
  { to: '/new-appointment', label: '➕ New Booking' },
  { to: '/doctors', label: '👨‍⚕️ Doctors' },
  { to: '/schedules', label: '🗓 Schedules' },
  { to: '/patients', label: '👤 Patients' },
  { to: '/reports', label: '📊 Reports' },
]

export default function Layout({ children }: { children: React.ReactNode }) {
  const navigate = useNavigate()

  function logout() {
    localStorage.removeItem('access_token')
    navigate('/login')
  }

  return (
    <div className="flex h-screen bg-gray-100">
      {/* Sidebar */}
      <aside className="w-56 bg-white border-r border-gray-200 flex flex-col">
        <div className="px-5 py-4 border-b border-gray-200">
          <h1 className="text-lg font-bold text-blue-600">MediBook</h1>
          <p className="text-xs text-gray-400">Admin Panel</p>
        </div>

        <nav className="flex-1 py-4 flex flex-col gap-1 px-2">
          {navItems.map(item => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `px-3 py-2 rounded-lg text-sm transition-colors ${
                  isActive
                    ? 'bg-blue-50 text-blue-700 font-medium'
                    : 'text-gray-600 hover:bg-gray-50'
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="px-4 py-4 border-t border-gray-200">
          <button
            onClick={logout}
            className="w-full text-left text-sm text-gray-400 hover:text-gray-600"
          >
            Sign out
          </button>
        </div>
      </aside>

      {/* Main content area */}
      <main className="flex-1 overflow-auto p-6">
        {children}
      </main>
    </div>
  )
}
