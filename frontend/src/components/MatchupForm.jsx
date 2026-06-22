import { useState } from 'react'

export default function MatchupForm({ onSubmit, loading, error }) {
  const [fighterA, setFighterA] = useState('')
  const [fighterB, setFighterB] = useState('')

  function handleSubmit(e) {
    e.preventDefault()
    if (fighterA.trim() && fighterB.trim()) {
      onSubmit(fighterA.trim(), fighterB.trim())
    }
  }

  return (
    <div>
      <div className="mb-10">
        <h2 className="text-3xl font-bold tracking-tight text-white">Predict a Fight</h2>
        <p className="text-zinc-400 mt-2">
          Enter two fighters and the AI agent will analyze their styles and predict the outcome.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-6">
        <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-4">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-widest text-zinc-400 mb-2">
              Fighter A
            </label>
            <input
              type="text"
              value={fighterA}
              onChange={(e) => setFighterA(e.target.value)}
              placeholder="e.g. Jon Jones"
              disabled={loading}
              className="w-full bg-zinc-800 border border-zinc-700 rounded-lg px-4 py-3 text-white placeholder-zinc-500 focus:outline-none focus:ring-2 focus:ring-red-500 focus:border-transparent disabled:opacity-50 transition"
            />
          </div>

          <div className="mt-6 text-zinc-500 font-bold text-sm">VS</div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-widest text-zinc-400 mb-2">
              Fighter B
            </label>
            <input
              type="text"
              value={fighterB}
              onChange={(e) => setFighterB(e.target.value)}
              placeholder="e.g. Stipe Miocic"
              disabled={loading}
              className="w-full bg-zinc-800 border border-zinc-700 rounded-lg px-4 py-3 text-white placeholder-zinc-500 focus:outline-none focus:ring-2 focus:ring-red-500 focus:border-transparent disabled:opacity-50 transition"
            />
          </div>
        </div>

        {error && (
          <div className="bg-red-950 border border-red-800 text-red-300 rounded-lg px-4 py-3 text-sm">
            {error}
          </div>
        )}

        <button
          type="submit"
          disabled={loading || !fighterA.trim() || !fighterB.trim()}
          className="w-full bg-red-600 hover:bg-red-500 disabled:bg-zinc-700 disabled:text-zinc-500 text-white font-semibold py-3 rounded-lg transition flex items-center justify-center gap-2"
        >
          {loading ? (
            <>
              <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24" fill="none">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
              </svg>
              Analyzing matchup...
            </>
          ) : (
            'Predict Winner'
          )}
        </button>

        {loading && (
          <p className="text-center text-zinc-500 text-sm">
            Scraping fighter stats and running AI analysis — this takes ~20 seconds.
          </p>
        )}
      </form>
    </div>
  )
}
