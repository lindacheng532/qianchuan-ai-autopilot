import http from '../http'

export async function runMonitoringOnce() {
  return (await http.post('/api/v1/monitor/run-once')).data
}
