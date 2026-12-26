const isFiniteNumber = value => typeof value === 'number' && Number.isFinite(value)

export function npsChartData(nps) {
  if (!nps || !isFiniteNumber(nps.score) || nps.score < -100 || nps.score > 100 || !(nps.scored_participants > 0)) return null
  const segments = [
    { label: 'Promoters', range: '9–10', value: nps.promoters_pct, color: '#52735a' },
    { label: 'Passives', range: '7–8', value: nps.passives_pct, color: '#c39439' },
    { label: 'Detractors', range: '0–6', value: nps.detractors_pct, color: '#c56a58' },
  ]
  if (segments.some(s => !isFiniteNumber(s.value) || s.value < 0 || s.value > 100)) return null
  if (Math.abs(segments.reduce((sum, s) => sum + s.value, 0) - 100) > .1) return null
  return { score: nps.score, position: (nps.score + 100) / 2, segments }
}

export function acceptablePriceGroups(prices) {
  const groups = new Map()
  for (const item of Array.isArray(prices) ? prices : []) {
    if (!isFiniteNumber(item.amount) || item.amount < 0 || !/^[A-Z]{3}$/.test(item.currency) ||
        typeof item.unit !== 'string' || !item.unit.trim() || item.agent_id == null || !item.evidence?.quote) continue
    const platform = item.platform || item.evidence.platform || 'phòng thảo luận'
    const key = JSON.stringify([item.currency, item.unit, platform])
    if (!groups.has(key)) groups.set(key, { key, currency: item.currency, unit: item.unit, platform, rows: [] })
    groups.get(key).rows.push({ ...item, agent_id: String(item.agent_id) })
  }
  return [...groups.values()].map(group => ({
    ...group,
    max: Math.max(1, ...group.rows.map(row => row.amount)),
    rows: group.rows.sort((a, b) => a.amount - b.amount || a.agent_id.localeCompare(b.agent_id)),
  }))
}

export function formatAmount(value, currency) {
  return `${new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 2 }).format(value)} ${currency}`
}
