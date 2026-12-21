// 统一的接口访问层：所有请求走同源 /api。
export class ApiError extends Error {
  constructor(message, status, code) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code || '';
  }
}

function buildQuery(params) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params || {})) {
    if (value !== undefined && value !== null && value !== '') {
      search.set(key, String(value));
    }
  }
  const text = search.toString();
  return text ? `?${text}` : '';
}

async function request(method, path, { params, body } = {}) {
  const options = { method, headers: { Accept: 'application/json' } };
  if (body !== undefined) {
    options.headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify(body);
  }
  let response;
  try {
    response = await fetch(path + buildQuery(params), options);
  } catch (err) {
    throw new ApiError('无法连接服务，请稍后重试', 0, 'NETWORK_ERROR');
  }
  const text = await response.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = null;
    }
  }
  if (!response.ok) {
    const detail = data && data.detail;
    const message = typeof detail === 'string' && detail ? detail : `请求失败（HTTP ${response.status}）`;
    throw new ApiError(message, response.status, '');
  }
  return data;
}

export const api = {
  listSpaces: () => request('GET', '/api/spaces'),
  listBookings: (params) => request('GET', '/api/bookings', { params }),
  createBooking: (payload) => request('POST', '/api/bookings', { body: payload }),
  cancelBooking: (id) => request('POST', `/api/bookings/${id}/cancel`),
  monthlyReport: (month) => request('GET', '/api/reports/monthly', { params: { month } }),
};
