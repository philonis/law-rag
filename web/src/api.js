/**
 * 统一 API 客户层
 * 所有后端请求通过此模块发出，组件不再直接 fetch。
 */

const BASE = '/api';

async function request(path, options = {}) {
  const url = `${BASE}${path}`;
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `请求失败: ${res.status}`);
  }

  // 某些删除接口返回空体或非 JSON，统一兜底。
  const text = await res.text();
  return text ? JSON.parse(text) : null;
}

// ── Cases ──
export const listCases = () => request('/cases');
export const getCase = (id) => request(`/cases/${id}`);
export const createCase = (data) =>
  request('/cases', { method: 'POST', body: JSON.stringify(data) });
export const updateCase = (id, data) =>
  request(`/cases/${id}`, { method: 'PUT', body: JSON.stringify(data) });

// ── Chat ──
export const sendChat = (data) =>
  request('/chat', { method: 'POST', body: JSON.stringify(data) });
export const sendCaseChat = (caseId, data) =>
  request(`/cases/${caseId}/chat`, { method: 'POST', body: JSON.stringify(data) });

// ── Hypotheses ──
export const listHypotheses = (caseId) =>
  request(`/cases/${caseId}/hypotheses`);
export const createHypothesis = (caseId, data) =>
  request(`/cases/${caseId}/hypotheses`, { method: 'POST', body: JSON.stringify(data) });
export const updateHypothesis = (hypId, data) =>
  request(`/hypotheses/${hypId}`, { method: 'PUT', body: JSON.stringify(data) });
export const deleteHypothesis = (hypId) =>
  request(`/hypotheses/${hypId}`, { method: 'DELETE' });
export const verifyHypothesis = (hypId, context) =>
  request(`/hypotheses/${hypId}/verify`, {
    method: 'POST',
    body: JSON.stringify(context ? { context } : {}),
  });

// ── Timeline ──
export const listTimeline = (caseId) =>
  request(`/cases/${caseId}/timeline`);
export const createTimelineEntry = (caseId, data) =>
  request(`/cases/${caseId}/timeline`, { method: 'POST', body: JSON.stringify(data) });
export const deleteTimelineEntry = (entryId) =>
  request(`/timeline/${entryId}`, { method: 'DELETE' });

// ── Documents ──
export const getCaseDocuments = (caseId) =>
  request(`/cases/${caseId}/documents`);
export const generateDocuments = (caseId, documentType = 'all') =>
  request(`/cases/${caseId}/documents/generate`, {
    method: 'POST',
    body: JSON.stringify({ document_type: documentType }),
  });
export const updateDocument = (docId, data) =>
  request(`/documents/${docId}`, { method: 'PUT', body: JSON.stringify(data) });
export const getDocumentExportUrl = (docId) =>
  `${BASE}/documents/${docId}/export`;

// ── Health ──
export const getHealth = () => request('/health');

export { request };
