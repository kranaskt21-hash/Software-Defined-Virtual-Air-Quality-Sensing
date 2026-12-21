import { Satellite, Clock, Sparkles, RefreshCw, Thermometer, Droplets, Wind } from 'lucide-react'
import { bandFor, POLLUTANTS, pollutantLabel } from '../data/constants'

export default function AQIGauge({ data, locationName, onRefresh }) {
  if (!data) return null
  const { aqi, confidence, pollutants, baseline, weather, source } = data
  const band = bandFor(aqi)
  const pct = Math.min(100, (aqi / 500) * 100)
  const updatedAt = new Date(data.generated_at)
  const isAI = source === 'gemini'

  return (
    <div className="bg-panel border border-line rounded-2xl p-6 relative overflow-hidden">
      <div className="absolute inset-0 bg-grid opacity-20 pointer-events-none" />

      <div className="relative flex flex-col md:flex-row items-center gap-8">
        {/* Radiating sensor rings around the estimated AQI — "virtual sensing"
            of a point with no physical station */}
        <div className="relative w-44 h-44 shrink-0 flex items-center justify-center">
          {['animate-pulse-ring', 'animate-pulse-ring-delay', 'animate-pulse-ring-delay2'].map((a) => (
            <span key={a} className={`absolute inset-0 rounded-full ${a}`} style={{ border: `1px solid ${band.color}66` }} />
          ))}
          <div
            className="relative w-32 h-32 rounded-full flex flex-col items-center justify-center border-2 bg-panel"
            style={{ borderColor: band.color, boxShadow: `0 0 50px -8px ${band.color}88` }}
          >
            <span className="font-display text-4xl font-bold" style={{ color: band.color }}>
              {aqi}
            </span>
            <span className="text-[10px] text-mist tracking-widest mt-0.5">AQI · CPCB</span>
          </div>
        </div>

        <div className="flex-1 w-full min-w-0">
          <div className="flex items-center justify-between gap-2 text-xs text-mist mb-1">
            <span className="flex items-center gap-2">
              <Satellite size={13} className="text-signal" />
              Virtual sensor · no physical station required
            </span>
            <button
              onClick={onRefresh}
              title="Ask Gemini for a fresh prediction"
              className="flex items-center gap-1 hover:text-signal transition-colors"
            >
              <RefreshCw size={12} /> Refresh
            </button>
          </div>
          <h1 className="font-display text-2xl font-semibold text-fog mb-1 truncate">{locationName}</h1>
          <div className="flex flex-wrap items-center gap-3 mb-4">
            <span
              className="text-sm font-medium px-2.5 py-0.5 rounded-full"
              style={{ color: band.color, backgroundColor: `${band.color}1A` }}
            >
              {band.label}
            </span>
            {data.dominant_pollutant && (
              <span className="text-xs text-mist">
                Dominant: <span className="text-fog font-medium">{pollutantLabel(data.dominant_pollutant)}</span>
              </span>
            )}
            <span className="text-xs text-mist flex items-center gap-1">
              <Clock size={12} /> updated {updatedAt.toLocaleTimeString()}
              {data.cached && ' (cached)'}
            </span>
          </div>

          <div className="w-full h-2 rounded-full bg-void overflow-hidden mb-5">
            <div className="h-full rounded-full transition-all duration-700" style={{ width: `${pct}%`, backgroundColor: band.color }} />
          </div>

          <div className="grid grid-cols-4 sm:grid-cols-7 gap-2">
            {POLLUTANTS.map((p) => (
              <Metric key={p.key} label={p.label} value={pollutants?.[p.key]} unit={p.unit} />
            ))}
          </div>

          {weather && (
            <div className="flex flex-wrap gap-4 text-xs text-mist mt-4">
              <span className="flex items-center gap-1"><Thermometer size={12} /> {weather.temp_c ?? '–'}°C</span>
              <span className="flex items-center gap-1"><Droplets size={12} /> {weather.humidity ?? '–'}% RH</span>
              <span className="flex items-center gap-1"><Wind size={12} /> {weather.wind_kmh ?? '–'} km/h</span>
            </div>
          )}
        </div>
      </div>

      {data.summary && (
        <div className="relative mt-6 bg-signal/5 border border-signal/20 rounded-xl px-4 py-3">
          <p className="flex items-center gap-1.5 text-[11px] font-medium text-signal mb-1">
            <Sparkles size={12} /> {isAI ? 'Gemini analysis' : 'Baseline analysis'}
          </p>
          <p className="text-sm text-fog leading-relaxed">{data.summary}</p>
        </div>
      )}

      <p className="relative text-xs text-mist mt-4">
        {isAI ? (
          <>
            Gemini confidence: <span className="text-signal font-medium">{confidence}%</span>
            {' · '}raw CAMS model baseline: <span className="font-mono">{baseline?.aqi}</span> ({baseline?.category})
          </>
        ) : (
          <>Computed with the CPCB formula from Copernicus CAMS concentrations (no AI correction).</>
        )}
      </p>
    </div>
  )
}

function Metric({ label, value, unit }) {
  return (
    <div className="bg-void/60 border border-line rounded-lg px-2 py-2">
      <p className="text-[10px] text-mist">{label}</p>
      <p className="text-sm font-mono text-fog">{value ?? '–'}</p>
      <p className="text-[9px] text-mist">{unit}</p>
    </div>
  )
}
