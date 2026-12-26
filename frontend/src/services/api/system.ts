import http from '../http'

export async function getHealth() {
  return (await http.get('/api/v1/health')).data
}
