import { createContext, useContext, useState, useEffect } from 'react'
import { authAPI } from '../api/client'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser]       = useState(() => {
    try { return JSON.parse(localStorage.getItem('ml_user')) } catch { return null }
  })
  const [loading, setLoading] = useState(true)

  // Verify token on mount
  useEffect(() => {
    const token = localStorage.getItem('ml_token')
    if (!token) { setLoading(false); return }

    authAPI.me()
      .then((res) => setUser(res.data.user))
      .catch(() => {
        localStorage.removeItem('ml_token')
        localStorage.removeItem('ml_user')
        setUser(null)
      })
      .finally(() => setLoading(false))
  }, [])

  const login = async (email, password) => {
    const res = await authAPI.login({ email, password })
    const { access_token, user: u } = res.data
    localStorage.setItem('ml_token', access_token)
    localStorage.setItem('ml_user', JSON.stringify(u))
    setUser(u)
    return u
  }

  const register = async (name, email, password) => {
    const res = await authAPI.register({ name, email, password })
    const { access_token, user: u } = res.data
    localStorage.setItem('ml_token', access_token)
    localStorage.setItem('ml_user', JSON.stringify(u))
    setUser(u)
    return u
  }

  const logout = async () => {
    try { await authAPI.logout() } catch { /* ignore */ }
    localStorage.removeItem('ml_token')
    localStorage.removeItem('ml_user')
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)
