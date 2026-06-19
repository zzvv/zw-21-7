import request from './request.js'

export function listPackages(params) {
  return request.get('/packages', { params })
}

export function getPackage(id) {
  return request.get(`/packages/${id}`)
}

export function createPackage(data) {
  return request.post('/packages', data)
}

export function updatePackage(id, data) {
  return request.put(`/packages/${id}`, data)
}

export function deletePackage(id) {
  return request.delete(`/packages/${id}`)
}

export function listPurchases(params) {
  return request.get('/packages/purchases', { params })
}

export function purchasePackage(data) {
  return request.post('/packages/purchases', data)
}

export function consumePackage(id) {
  return request.post(`/packages/purchases/${id}/consume`)
}

export function getStudentPackages(sid, instrument) {
  const params = instrument ? { instrument } : {}
  return request.get(`/packages/students/${sid}/packages`, { params })
}
