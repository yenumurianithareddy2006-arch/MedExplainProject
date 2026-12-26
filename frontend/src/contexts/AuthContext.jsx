import React, { createContext, useContext, useEffect, useState } from 'react'
import { api, getToken, setToken } from '../api/client'
import { useLanguage } from './LanguageContext'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const { setLang } = useLanguage()

  useEffect(() => {
    const token = getToken()
    if (!token) {
      setLoading(false)
      return
    }
    api
      .me()
      .then((u) => {
        setUser(u)
        if (u.preferred_language) setLang(u.preferred_language)
      })
      .catch(() => {
        setToken(null)
        setUser(null)
      })
      .finally(() => setLoading(false))
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const login = async (email, password) => {
    const res = await api.login({ email, password })
    setToken(res.access_token)
    setUser(res.user)
    if (res.user.preferred_language) setLang(res.user.preferred_language)
    return res.user
  }

  const register = async (payload) => {
    const res = await api.register(payload)
    setToken(res.access_token)
    setUser(res.user)
    if (res.user.preferred_language) setLang(res.user.preferred_language)
    return res.user
  }

  const logout = () => {
    setToken(null)
    setUser(null)
  }

  const updateUser = (u) => {
    setUser(u)
    if (u?.preferred_language) setLang(u.preferred_language)
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, updateUser }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}
