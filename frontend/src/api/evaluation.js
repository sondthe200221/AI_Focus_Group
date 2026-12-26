import service from './index'

export const getSystemEvaluation = () => service.get('/api/evaluation')
export const saveSurveyBenchmark = (reportId, data) =>
  service.put(`/api/evaluation/${encodeURIComponent(reportId)}/benchmark`, data)
