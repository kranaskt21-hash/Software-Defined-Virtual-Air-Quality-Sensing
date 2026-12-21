import { useEffect, useState } from 'react'
import { Flame, Loader2 } from 'lucide-react'
import { AQI_BANDS, bandFor } from '../data/constants'
import { apiFetch } from '../lib/api'

// Live AQI on a 5×5 grid (~15 km spacing) around the query point, computed
// from current CAMS concentrations at each grid node.
export default function HealthHeatmap({ lat, lon, token }) {
  const [cells, setCells] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    const ctrl = new AbortController()
    setCells(null)
    setError('')
    apiFetch(`/v1/heatmap?lat=${lat}&lon=${lon}`, { token, signal: ctrl.signal })
      .then((d) => setCells(d.cells))
      .catch((e) => e.name !== 'AbortError' && setError(e.message))
    return () => ctrl.abort()
  }, [lat, lon, token])

  const center = cells ? Math.floor(cells.length / 2) : -1

  return (
    <div className="bg-panel border border-line rounded-2xl p-5">
      <div className="flex items-center gap-2 mb-1">
        <Flame size={16} className="text-ember" />
        <h2 className="font-display text-sm font-medium text-fog">Health-Risk Heatmap</h2>
      </div>
      <p className="text-xs text-mist mb-4">Live AQI across a ~60 km area around the query point (north up)</p>

      {error && <p className="text-xs text-ember mb-4">{error}</p>}
      {!cells && !error && (
        <div className="aspect-square max-h-72 flex items-center justify-center text-xs text-mist gap-2">
          <Loader2 size={14} className="animate-spin" /> Sampling grid…
        </div>
      )}

      {cells && (
        <div className="grid grid-cols-5 gap-1.5 mb-4">
          {cells.map((c, i) => {
            const band = bandFor(c.aqi)
            return (
              <div
                key={i}
                title={`${c.lat.toFixed(2)}, ${c.lon.toFixed(2)} · AQI ${c.aqi} (${c.category})`}
                className="aspect-square rounded-md relative flex items-center justify-center text-[11px] font-mono text-fog"
                style={{ backgroundColor: `${band.color}${i === center ? 'DD' : '66'}` }}
              >
                {c.aqi}
                {i === center && <span className="absolute top-1 right-1 w-1.5 h-1.5 rounded-full bg-white border border-mist" />}
              </div>
            )
          })}
        </div>
      )}

      <div className="flex flex-wrap gap-3 text-[10px] text-mist">
        {AQI_BANDS.map((b) => (
          <span key={b.label} className="flex items-center gap-1">
            <span className="w-2 h-2 rounded-sm" style={{ backgroundColor: b.color }} />
            {b.label}
          </span>
        ))}
      </div>
    </div>
  )
}
