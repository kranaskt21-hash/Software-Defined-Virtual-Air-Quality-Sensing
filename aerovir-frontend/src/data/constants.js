// Shared AQI constants (Indian CPCB National AQI bands).

export const AQI_BANDS = [
  { max: 50, label: 'Good', color: '#4ADE80' },
  { max: 100, label: 'Satisfactory', color: '#A3E635' },
  { max: 200, label: 'Moderate', color: '#FACC15' },
  { max: 300, label: 'Poor', color: '#FB923C' },
  { max: 400, label: 'Very Poor', color: '#F87171' },
  { max: 500, label: 'Severe', color: '#A855F7' },
]

export function bandFor(aqi) {
  return AQI_BANDS.find((b) => aqi <= b.max) || AQI_BANDS[AQI_BANDS.length - 1]
}

export const PRESET_LOCATIONS = [
  { name: 'Patiala, Punjab', lat: 30.3398, lon: 76.3869 },
  { name: 'Delhi NCR', lat: 28.6139, lon: 77.209 },
  { name: 'Mumbai, Maharashtra', lat: 19.076, lon: 72.8777 },
  { name: 'Chennai, Tamil Nadu', lat: 13.0827, lon: 80.2707 },
  { name: 'Guwahati, Assam', lat: 26.1445, lon: 91.7362 },
]

export const POLLUTANTS = [
  { key: 'pm25', label: 'PM2.5', unit: 'µg/m³' },
  { key: 'pm10', label: 'PM10', unit: 'µg/m³' },
  { key: 'no2', label: 'NO₂', unit: 'µg/m³' },
  { key: 'so2', label: 'SO₂', unit: 'µg/m³' },
  { key: 'co', label: 'CO', unit: 'mg/m³' },
  { key: 'o3', label: 'O₃', unit: 'µg/m³' },
  { key: 'nh3', label: 'NH₃', unit: 'µg/m³' },
]

export const pollutantLabel = (key) => POLLUTANTS.find((p) => p.key === key)?.label || key

export function hourLabel(h) {
  return h === 0 ? 'Now' : `+${h}h`
}

// Health-risk classification of each forecast step, for the safe-window strip.
export function getSafeWindows(forecast) {
  return forecast
    .filter((_, i) => i % 2 === 0)
    .map((p) => ({
      ...p,
      safe: p.aqi <= 100,
      risk: p.aqi <= 100 ? 'Safe' : p.aqi <= 200 ? 'Caution' : 'Avoid',
    }))
}
