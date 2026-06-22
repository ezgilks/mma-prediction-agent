import axios from 'axios'

const api = axios.create({ baseURL: 'http://localhost:8000' })

export const predictMatchup = (fighterA, fighterB) =>
  api.post('/matchups/predict', { fighter_a: fighterA, fighter_b: fighterB })

export const getFighter = (name) =>
  api.get(`/fighters/${encodeURIComponent(name)}`)

export const getPredictions = () =>
  api.get('/predictions/')

export const updateResult = (id, actualWinner, actualMethod) =>
  api.patch(`/predictions/${id}/result`, { actual_winner: actualWinner, actual_method: actualMethod })

export const getAccuracy = () =>
  api.get('/matchups/accuracy')
