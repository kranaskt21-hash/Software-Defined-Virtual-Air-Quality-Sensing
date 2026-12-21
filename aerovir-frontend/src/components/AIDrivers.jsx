import { BrainCircuit } from 'lucide-react'

// Explainability panel: the factors Gemini says are driving this prediction.
export default function AIDrivers({ drivers, source }) {
  if (!drivers?.length) return null
  const maxAbs = Math.max(...drivers.map((f) => Math.abs(f.impact)), 0.01)

  return (
    <div className="bg-panel border border-line rounded-2xl p-5">
      <div className="flex items-center gap-2 mb-1">
        <BrainCircuit size={16} className="text-signal" />
        <h2 className="font-display text-sm font-medium text-fog">Why this prediction?</h2>
      </div>
      <p className="text-xs text-mist mb-4">
        {source === 'gemini' ? 'Factors Gemini identified as driving the AQI here' : 'Pollutant sub-indices driving the AQI'}
      </p>

      <div className="space-y-3">
        {drivers.map((f) => {
          const positive = f.impact >= 0
          return (
            <div key={f.name}>
              <div className="flex justify-between text-xs mb-1 gap-2">
                <span className="text-fog font-medium">{f.name}</span>
                <span className={positive ? 'text-ember' : 'text-signal'}>
                  {positive ? '+' : ''}
                  {f.impact}
                </span>
              </div>
              <div className="w-full h-1.5 bg-void rounded-full overflow-hidden flex">
                <div
                  className={`h-full rounded-full ${positive ? 'bg-ember' : 'bg-signal'}`}
                  style={{ width: `${(Math.abs(f.impact) / maxAbs) * 100}%` }}
                />
              </div>
              {f.explanation && <p className="text-[11px] text-mist mt-1 leading-snug">{f.explanation}</p>}
            </div>
          )
        })}
      </div>

      <p className="text-[11px] text-mist mt-4 leading-relaxed">
        Coral bars push the AQI <span className="text-ember">higher</span>; teal bars pull it{' '}
        <span className="text-signal">lower</span>.
      </p>
    </div>
  )
}
