import { ComposedChart, Area, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Legend } from 'recharts'
import { TrendingUp } from 'lucide-react'
import { bandFor, hourLabel } from '../data/constants'

export default function ForecastChart({ forecast, baseline, source }) {
  if (!forecast?.length) return null
  const isAI = source === 'gemini'
  const baseByHour = Object.fromEntries((baseline || []).map((p) => [p.hour, p.aqi]))
  const data = forecast.map((p) => ({
    label: hourLabel(p.hour),
    aqi: p.aqi,
    baseline: isAI ? baseByHour[p.hour] : undefined,
  }))
  const peak = forecast.reduce((a, b) => (b.aqi > a.aqi ? b : a))
  const best = forecast.reduce((a, b) => (b.aqi < a.aqi ? b : a))

  return (
    <div className="bg-panel border border-line rounded-2xl p-5">
      <div className="flex items-center gap-2 mb-1">
        <TrendingUp size={16} className="text-signal" />
        <h2 className="font-display text-sm font-medium text-fog">48-hour AQI Forecast</h2>
      </div>
      <p className="text-xs text-mist mb-4">
        {isAI
          ? 'Gemini forecast (accounts for boundary-layer mixing, wind, rain washout & local sources) vs. the raw CAMS model'
          : 'CPCB AQI computed from the Copernicus CAMS 48h pollutant forecast'}
      </p>

      <div className="h-64">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
            <defs>
              <linearGradient id="aqiFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#1FBFA8" stopOpacity={0.35} />
                <stop offset="100%" stopColor="#1FBFA8" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid stroke="#DFE3EE" strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey="label" tick={{ fill: '#6B7394', fontSize: 11 }} axisLine={{ stroke: '#DFE3EE' }} tickLine={false} interval={1} />
            <YAxis tick={{ fill: '#6B7394', fontSize: 11 }} axisLine={false} tickLine={false} width={30} />
            <Tooltip
              contentStyle={{ background: '#FFFFFF', border: '1px solid #DFE3EE', borderRadius: 8, fontSize: 12, color: '#2D3250' }}
              labelStyle={{ color: '#2D3250' }}
              formatter={(v, name) => [`${v} · ${bandFor(v).label}`, name]}
            />
            {isAI && <Legend wrapperStyle={{ fontSize: 11 }} />}
            <Area name={isAI ? 'Gemini prediction' : 'AQI'} type="monotone" dataKey="aqi" stroke="#1FBFA8" strokeWidth={2} fill="url(#aqiFill)" dot={false} />
            {isAI && (
              <Line name="CAMS baseline" type="monotone" dataKey="baseline" stroke="#6B7394" strokeDasharray="4 4" strokeWidth={1.5} dot={false} />
            )}
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      <div className="flex flex-wrap gap-4 mt-3 text-xs text-mist">
        <span>
          Peak: <span className="font-medium" style={{ color: bandFor(peak.aqi).color }}>{peak.aqi}</span> at {hourLabel(peak.hour)}
        </span>
        <span>
          Cleanest: <span className="font-medium" style={{ color: bandFor(best.aqi).color }}>{best.aqi}</span> at {hourLabel(best.hour)}
        </span>
      </div>
    </div>
  )
}
