import axios from 'axios'

// All API calls go to Railway. The base URL is read from .env
const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL,
})

// Automatically attach the JWT token to every request
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// If the token expires (401), clear storage and go back to login
api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem('access_token')
      window.location.href = '/login'
    }
    return Promise.reject(err)
  }
)

export default api
