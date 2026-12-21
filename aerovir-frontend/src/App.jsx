import { useState, useCallback, useRef } from 'react'
import { AlertTriangle, RefreshCw } from 'lucide-react'
import Sidebar from './components/Sidebar'
import Header from './components/Header'
import LocationSearch from './components/LocationSearch'
import AQIGauge from './components/AQIGauge'
import ForecastChart from './components/ForecastChart'
import HazardPanel from './components/HazardPanel'
import HealthHeatmap from './components/HealthHeatmap'
import SafeWindow from './components/SafeWindow'
import AIDrivers from './components/AIDrivers'
import AIAdvisor from './components/AIAdvisor'
import AuthPage from './components/AuthPage'
import { useAuth } from './context/AuthContext'
import { apiFetch } from './lib/api'
import { PRESET_LOCATIONS } from './data/constants'

export default function App() {
  const { user, token, loading: authLoading, logout } = useAuth()
  const [active, setActive] = useState('sensing')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [coords, setCoords] = useState({ lat: PRESET_LOCATIONS[0].lat, lon: PRESET_LOCATIONS[0].lon })
  const [locationName, setLocationName] = useState(PRESET_LOCATIONS[0].name)
  const [insight, setInsight] = useState(null)
  const requestId = useRef(0)

  // One call → live CAMS/Open-Meteo data + Gemini prediction for the coordinate.
  const runInference = useCallback(
    async (lat, lon, name = null, refresh = false) => {
      const id = ++requestId.current
      setLoading(true)
      setError('')
      setCoords({ lat, lon })
      const preset = PRESET_LOCATIONS.find((p) => p.lat === lat && p.lon === lon)
      const hint = name || preset?.name || null
      setLocationName(hint || `${lat.toFixed(4)}, ${lon.toFixed(4)}`)

      try {
        const data = await apiFetch('/v1/insights', {
          token,
          method: 'POST',
          body: { lat, lon, name: hint, refresh },
        })
        if (id !== requestId.current) return // a newer request superseded this one
        setInsight(data)
        if (data.location_name) setLocationName(data.location_name)
      } catch (e) {
        if (id !== requestId.current) return
        if (e.status === 401) return logout()
        setError(e.message)
      } finally {
        if (id === requestId.current) setLoading(false)
      }
    },
    [token, logout]
  )

  if (authLoading) {
    return (
      <div className="min-h-screen bg-void flex items-center justify-center text-fog">
        Loading...
      </div>
    )
  }

  if (!user) {
    return <AuthPage />
  }

  const stale = loading && insight

  return (
    <div className="min-h-screen bg-void text-fog font-body flex">
      <Sidebar active={active} setActive={setActive} insight={insight} />

      <div className="flex-1 flex flex-col min-w-0">
        <Header active={active} setActive={setActive} user={user} onLogout={logout} />

        <main className="flex-1 px-4 sm:px-6 lg:px-8 py-6 max-w-6xl mx-auto w-full">
          <LocationSearch onLocate={runInference} loading={loading} token={token} />

          {error && (
            <div className="mt-4 flex items-start gap-2 bg-ember/10 border border-ember/30 rounded-xl px-4 py-3 text-sm text-fog">
              <AlertTriangle size={16} className="text-ember mt-0.5 shrink-0" />
              <div className="flex-1">{error}</div>
              <button
                onClick={() => runInference(coords.lat, coords.lon)}
                className="text-xs flex items-center gap-1 text-ember hover:underline"
              >
                <RefreshCw size={12} /> Retry
              </button>
            </div>
          )}

          {insight?.warning && (
            <div className="mt-4 flex items-start gap-2 bg-moderate/10 border border-moderate/40 rounded-xl px-4 py-3 text-xs text-fog">
              <AlertTriangle size={14} className="text-moderate mt-0.5 shrink-0" />
              {insight.warning}
            </div>
          )}

          <div className="h-6" />

          {!insight && loading && <LoadingCard />}

          <div className={`transition-opacity ${stale ? 'opacity-50 pointer-events-none' : ''}`}>
            {insight && active === 'sensing' && (
              <div className="space-y-6">
                <AQIGauge
                  data={insight}
                  locationName={locationName}
                  onRefresh={() => runInference(coords.lat, coords.lon, locationName, true)}
                />
                <ForecastChart forecast={insight.forecast} baseline={insight.baseline?.forecast} source={insight.source} />
              </div>
            )}

            {insight && active === 'hazard' && (
              <div className="space-y-6">
                <HazardPanel hazard={insight.hazard} weather={insight.weather} source={insight.source} />
              </div>
            )}

            {insight && active === 'health' && (
              <div className="space-y-6">
                <AIAdvisor
                  key={`${coords.lat},${coords.lon}`}
                  insight={insight} coords={coords} locationName={locationName} token={token} />
                <div className="grid md:grid-cols-2 gap-6">
                  <HealthHeatmap lat={coords.lat} lon={coords.lon} token={token} />
                  <AIDrivers drivers={insight.drivers} source={insight.source} />
                </div>
                <SafeWindow forecast={insight.forecast} />
              </div>
            )}
          </div>

          <footer className="mt-10 pb-6 text-center text-[11px] text-mist">
            AeroVir · Virtual Air Quality Monitoring & Multi-Hazard Intelligence System · Predictions by
            Google Gemini on live Copernicus CAMS / Open-Meteo data · Thapar Institute of Engineering &
            Technology · Capstone 2026
          </footer>
        </main>
      </div>
    </div>
  )
}

function LoadingCard() {
  return (
    <div className="bg-panel border border-line rounded-2xl p-10 flex flex-col items-center text-center gap-3">
      <span className="relative w-14 h-14 flex items-center justify-center">
        <span className="absolute inset-0 rounded-full border border-signal/60 animate-pulse-ring" />
        <span className="absolute inset-0 rounded-full border border-signal/60 animate-pulse-ring-delay" />
        <span className="w-3 h-3 rounded-full bg-signal" />
      </span>
      <p className="text-sm text-fog font-medium">Sensing the atmosphere…</p>
      <p className="text-xs text-mist max-w-sm">
        Fetching live pollutant & weather data and asking Gemini for a prediction. This usually takes
        5–15 seconds.
      </p>
    </div>
  )
}
