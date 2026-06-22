import { useState } from 'react'
import MatchupForm from './components/MatchupForm'
import PredictionCard from './components/PredictionCard'
import { predictMatchup, getFighter } from './api/client'

export default function App() {
  const [prediction, setPrediction] = useState(null)
  const [fighters, setFighters] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  async function handlePredict(fighterA, fighterB) {
    setLoading(true)
    setError(null)
    setPrediction(null)
    setFighters(null)

    try {
      const { data } = await predictMatchup(fighterA, fighterB)
      setPrediction(data)

      // Fighter records are cached in the DB after prediction, so these are fast.
      const [{ data: fa }, { data: fb }] = await Promise.all([
        getFighter(fighterA),
        getFighter(fighterB),
      ])
      setFighters({ [fighterA]: fa, [fighterB]: fb })
    } catch (err) {
      setError(err.response?.data?.detail ?? 'Something went wrong. Is the backend running?')
    } finally {
      setLoading(false)
    }
  }

  function handleReset() {
    setPrediction(null)
    setFighters(null)
    setError(null)
  }

  return (
    <div className="min-h-screen bg-zinc-950 text-white">
      <header className="border-b border-zinc-800">
        <div className="max-w-2xl mx-auto px-4 py-5 flex items-baseline gap-3">
          <h1 className="text-lg font-bold tracking-tight">MMA Prediction Agent</h1>
          <span className="text-zinc-500 text-sm">AI-powered fight analysis</span>
        </div>
      </header>

      <main className="max-w-2xl mx-auto px-4 py-12">
        {prediction ? (
          <PredictionCard
            prediction={prediction}
            fighters={fighters}
            onReset={handleReset}
          />
        ) : (
          <MatchupForm onSubmit={handlePredict} loading={loading} error={error} />
        )}
      </main>
    </div>
  )
}
