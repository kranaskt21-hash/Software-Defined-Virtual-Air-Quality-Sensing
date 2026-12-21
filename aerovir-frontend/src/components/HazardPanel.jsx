import { CloudRain, CloudLightning, Wind as WindIcon, AlertTriangle, Gauge, Tornado, Droplets, Sparkles } from 'lucide-react'

export default function HazardPanel({ hazard, source }) {
  if (!hazard) return null
  const anyAlert = hazard.rain_alert || hazard.storm_alert || hazard.cyclone_alert

  return (
    <div className={`bg-panel border rounded-2xl p-5 ${anyAlert ? 'border-ember/50 shadow-emberglow' : 'border-line'}`}>
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <WindIcon size={16} className="text-ember" />
          <h2 className="font-display text-sm font-medium text-fog">Multi-Hazard Intelligence · next 48h</h2>
        </div>
        {anyAlert && (
          <span className="flex items-center gap-1 text-xs text-ember font-medium">
            <AlertTriangle size={13} /> Early warning active
          </span>
        )}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mb-4">
        <HazardGauge icon={CloudRain} label="Heavy rain" value={hazard.rain_probability} alert={hazard.rain_alert} />
        <HazardGauge icon={CloudLightning} label="Thunderstorm" value={hazard.thunderstorm_probability} alert={hazard.storm_alert} />
        <HazardGauge icon={Tornado} label="Cyclone" value={hazard.cyclone_probability} alert={hazard.cyclone_alert} />
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs text-mist mb-4">
        <Stat icon={Gauge} label="Pressure" value={hazard.pressure_hpa != null ? `${hazard.pressure_hpa} hPa` : '–'} />
        <Stat icon={WindIcon} label="Wind" value={hazard.wind_speed_kmh != null ? `${hazard.wind_speed_kmh} km/h` : '–'} />
        <Stat icon={WindIcon} label="Max gust" value={hazard.gust_kmh != null ? `${hazard.gust_kmh} km/h` : '–'} />
        <Stat icon={Droplets} label="Rain 48h" value={hazard.total_rain_mm_48h != null ? `${hazard.total_rain_mm_48h} mm` : '–'} />
      </div>

      <div className={`rounded-lg px-3 py-2.5 text-xs text-fog border ${anyAlert ? 'bg-ember/10 border-ember/30' : 'bg-signal/5 border-signal/20'}`}>
        <p className={`flex items-center gap-1.5 font-medium mb-1 ${anyAlert ? 'text-ember' : 'text-signal'}`}>
          <Sparkles size={12} /> {source === 'gemini' ? 'Gemini hazard assessment' : 'Hazard outlook'}
        </p>
        {hazard.summary}
        {hazard.cyclone_alert && hazard.spread_radius_km > 0 && (
          <p className="mt-1.5">
            Projected impact zone: ~<span className="font-medium">{hazard.spread_radius_km} km</span> from the system centre.
            Follow advisories from IMD and your local Disaster Management Authority.
          </p>
        )}
      </div>
    </div>
  )
}

function Stat({ icon: Icon, label, value }) {
  return (
    <div className="flex items-center gap-2 bg-void/60 border border-line rounded-lg px-3 py-2">
      <Icon size={13} className="text-signal shrink-0" />
      <span>
        {label}: <span className="text-fog font-mono">{value}</span>
      </span>
    </div>
  )
}

function HazardGauge({ icon: Icon, label, value, alert }) {
  return (
    <div className="bg-void/60 border border-line rounded-lg p-3">
      <div className="flex items-center gap-1.5 text-mist text-[11px] mb-2">
        <Icon size={12} />
        {label} probability
      </div>
      <span className={`font-display text-xl font-semibold ${alert ? 'text-ember' : 'text-fog'}`}>{value}%</span>
      <div className="w-full h-1.5 rounded-full bg-panel2 overflow-hidden mt-1.5">
        <div className={`h-full rounded-full ${alert ? 'bg-ember' : 'bg-signal'}`} style={{ width: `${value}%` }} />
      </div>
    </div>
  )
}
