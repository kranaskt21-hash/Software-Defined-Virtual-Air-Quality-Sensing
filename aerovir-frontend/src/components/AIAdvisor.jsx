import { useState } from 'react'
import { HeartPulse, Send, Loader2, ShieldAlert, Sun, Sparkles } from 'lucide-react'
import { apiFetch } from '../lib/api'

const SUGGESTIONS = [
  'Is it safe to go for a run this evening?',
  'Should my child wear a mask to school tomorrow?',
  'When should I open the windows to air out my home?',
]

export default function AIAdvisor({ insight, coords, locationName, token }) {
  const [question, setQuestion] = useState('')
  const [thread, setThread] = useState([])
  const [busy, setBusy] = useState(false)
  const health = insight?.health
  if (!health) return null

  async function ask(q) {
    const text = (q ?? question).trim()
    if (text.length < 2 || busy) return
    setQuestion('')
    setThread((t) => [...t, { role: 'user', text }])
    setBusy(true)
    try {
      const res = await apiFetch('/v1/ask', {
        token,
        method: 'POST',
        body: { lat: coords.lat, lon: coords.lon, name: locationName, question: text },
      })
      setThread((t) => [...t, { role: 'ai', text: res.answer }])
    } catch (e) {
      setThread((t) => [...t, { role: 'error', text: e.message }])
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="bg-panel border border-line rounded-2xl p-5">
      <div className="flex items-center gap-2 mb-4">
        <HeartPulse size={16} className="text-ember" />
        <h2 className="font-display text-sm font-medium text-fog">AI Health Advisor</h2>
        {insight.source === 'gemini' && (
          <span className="ml-auto flex items-center gap-1 text-[10px] text-signal">
            <Sparkles size={11} /> Gemini
          </span>
        )}
      </div>

      <div className="grid md:grid-cols-2 gap-4 mb-4">
        <div className="bg-void/60 border border-line rounded-lg p-3">
          <p className="text-[11px] text-mist mb-1">Everyone</p>
          <p className="text-sm text-fog leading-snug">{health.general}</p>
        </div>
        <div className="bg-void/60 border border-line rounded-lg p-3">
          <p className="text-[11px] text-mist mb-1">Children, elderly, asthma & heart patients</p>
          <p className="text-sm text-fog leading-snug">{health.sensitive}</p>
        </div>
      </div>

      <div className="flex flex-wrap gap-2 mb-3 text-xs">
        {health.mask_recommended && (
          <span className="flex items-center gap-1 px-2.5 py-1 rounded-full bg-ember/10 text-ember border border-ember/30">
            <ShieldAlert size={12} /> N95 mask recommended outdoors
          </span>
        )}
        {health.best_time_outdoors && (
          <span className="flex items-center gap-1 px-2.5 py-1 rounded-full bg-signal/10 text-signal border border-signal/30">
            <Sun size={12} /> Best time outdoors: {health.best_time_outdoors}
          </span>
        )}
      </div>

      {health.activities?.length > 0 && (
        <ul className="text-sm text-fog space-y-1 mb-4 list-disc pl-5 marker:text-signal">
          {health.activities.map((a) => (
            <li key={a}>{a}</li>
          ))}
        </ul>
      )}

      <div className="border-t border-line pt-4">
        <p className="text-xs text-mist mb-2">Ask Gemini about the air here</p>

        {thread.length > 0 && (
          <div className="space-y-2 mb-3 max-h-72 overflow-y-auto pr-1">
            {thread.map((m, i) => (
              <div
                key={i}
                className={`text-sm rounded-lg px-3 py-2 whitespace-pre-wrap leading-relaxed ${
                  m.role === 'user'
                    ? 'bg-signal/10 text-fog ml-8'
                    : m.role === 'error'
                    ? 'bg-ember/10 text-ember'
                    : 'bg-void/70 border border-line text-fog mr-8'
                }`}
              >
                {m.text}
              </div>
            ))}
            {busy && (
              <div className="flex items-center gap-2 text-xs text-mist">
                <Loader2 size={13} className="animate-spin" /> Gemini is thinking…
              </div>
            )}
          </div>
        )}

        {thread.length === 0 && (
          <div className="flex flex-wrap gap-2 mb-3">
            {SUGGESTIONS.map((s) => (
              <button
                key={s}
                onClick={() => ask(s)}
                className="text-xs px-3 py-1.5 rounded-full border border-line text-mist hover:text-signal hover:border-signal/50 transition-colors text-left"
              >
                {s}
              </button>
            ))}
          </div>
        )}

        <form
          onSubmit={(e) => {
            e.preventDefault()
            ask()
          }}
          className="flex gap-2"
        >
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            maxLength={500}
            placeholder="e.g. Can I take my newborn for a walk today?"
            className="flex-1 min-w-0 bg-void border border-line rounded-lg px-3 py-2 text-sm text-fog placeholder:text-mist focus:outline-none focus:ring-1 focus:ring-signal focus:border-signal"
          />
          <button
            type="submit"
            disabled={busy || question.trim().length < 2}
            className="flex items-center gap-1.5 bg-signal text-white text-sm font-medium px-4 py-2 rounded-lg hover:bg-signal2 transition-colors disabled:opacity-50"
          >
            {busy ? <Loader2 size={14} className="animate-spin" /> : <Send size={14} />}
            Ask
          </button>
        </form>
      </div>
    </div>
  )
}
