function Record({ fighter }) {
  if (!fighter) return <span className="text-zinc-500 text-sm">Loading...</span>
  const { wins = 0, losses = 0, draws = 0, no_contests = 0 } = fighter
  const parts = [`${wins}-${losses}-${draws}`]
  if (no_contests > 0) parts.push(`${no_contests} NC`)
  return <span className="text-zinc-300 text-sm font-mono">{parts.join(' · ')}</span>
}

function ConfidenceBar({ value }) {
  const pct = Math.round(value * 100)
  const color = pct >= 70 ? 'bg-green-500' : pct >= 50 ? 'bg-amber-500' : 'bg-zinc-500'
  return (
    <div>
      <div className="flex justify-between items-baseline mb-1.5">
        <span className="text-xs font-semibold uppercase tracking-widest text-zinc-400">Confidence</span>
        <span className="text-white font-bold text-lg">{pct}%</span>
      </div>
      <div className="h-2 bg-zinc-800 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-700 ${color}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  )
}

export default function PredictionCard({ prediction, fighters, onReset }) {
  const {
    fighter_a_name,
    fighter_b_name,
    predicted_winner,
    confidence,
    predicted_method,
    reasoning,
  } = prediction

  const advantages = reasoning?.key_advantages ?? {}
  const analysis = reasoning?.reasoning ?? ''
  const loser = predicted_winner === fighter_a_name ? fighter_b_name : fighter_a_name

  return (
    <div className="space-y-6">
      {/* Winner banner */}
      <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-6">
        <p className="text-xs font-semibold uppercase tracking-widest text-red-500 mb-3">
          Predicted Winner
        </p>
        <p className="text-4xl font-black text-white tracking-tight">{predicted_winner}</p>
        <p className="text-zinc-400 mt-1">
          by <span className="text-white font-semibold">{predicted_method}</span>
        </p>
      </div>

      {/* Fighter records */}
      <div className="grid grid-cols-2 gap-3">
        {[fighter_a_name, fighter_b_name].map((name) => {
          const isWinner = name === predicted_winner
          return (
            <div
              key={name}
              className={`rounded-xl p-4 border ${
                isWinner
                  ? 'bg-zinc-900 border-red-700'
                  : 'bg-zinc-900 border-zinc-800'
              }`}
            >
              <div className="flex items-start justify-between gap-2 mb-1">
                <p className={`font-bold text-sm leading-tight ${isWinner ? 'text-white' : 'text-zinc-300'}`}>
                  {name}
                </p>
                {isWinner && (
                  <span className="text-xs bg-red-600 text-white font-semibold px-2 py-0.5 rounded-full shrink-0">
                    WIN
                  </span>
                )}
              </div>
              <Record fighter={fighters?.[name]} />
              {advantages[name] && (
                <p className="text-zinc-400 text-xs mt-2 leading-relaxed">{advantages[name]}</p>
              )}
            </div>
          )
        })}
      </div>

      {/* Confidence */}
      <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-6">
        <ConfidenceBar value={confidence} />
      </div>

      {/* Analysis */}
      {analysis && (
        <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-6">
          <p className="text-xs font-semibold uppercase tracking-widest text-zinc-400 mb-3">
            Analysis
          </p>
          <p className="text-zinc-300 text-sm leading-relaxed">{analysis}</p>
        </div>
      )}

      <button
        onClick={onReset}
        className="w-full border border-zinc-700 hover:border-zinc-500 text-zinc-400 hover:text-white font-semibold py-3 rounded-lg transition"
      >
        New Prediction
      </button>
    </div>
  )
}
