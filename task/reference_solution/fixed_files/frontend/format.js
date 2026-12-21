// 日期时间与金额格式化。
// 业务约定：运营时区固定为 UTC+08:00（Asia/Shanghai，无夏令时）；
// 页面展示、时间输入与日期筛选都按运营时区处理，不依赖浏览器所在时区。
export const BUSINESS_OFFSET_MINUTES = 8 * 60;

const pad = (n) => String(n).padStart(2, '0');

// 把接口返回的 ISO 时刻转成运营时区的 "YYYY-MM-DD HH:MM"。
export function formatLocalMinute(iso) {
  if (!iso) return '';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '';
  // 显式平移到 UTC+8 后读取 UTC 字段，避免受浏览器本地时区影响。
  const shifted = new Date(date.getTime() + BUSINESS_OFFSET_MINUTES * 60000);
  const y = shifted.getUTCFullYear();
  const mo = pad(shifted.getUTCMonth() + 1);
  const d = pad(shifted.getUTCDate());
  const hh = pad(shifted.getUTCHours());
  const mm = pad(shifted.getUTCMinutes());
  return `${y}-${mo}-${d} ${hh}:${mm}`;
}

// <input type="datetime-local"> 的值是运营时区的墙上时间：
// "2026-12-31T22:00" => "2026-12-31T22:00:00+08:00"（带偏移的绝对时刻）。
export function localInputToIso(value) {
  if (!value) return '';
  const [datePart, timePart = '00:00'] = String(value).split('T');
  const [hh = '00', mm = '00'] = timePart.split(':');
  return `${datePart}T${pad(Number(hh))}:${pad(Number(mm))}:00+08:00`;
}

// 当前运营月份（YYYY-MM）。
export function currentBusinessMonth() {
  const shifted = new Date(Date.now() + BUSINESS_OFFSET_MINUTES * 60000);
  return `${shifted.getUTCFullYear()}-${pad(shifted.getUTCMonth() + 1)}`;
}

// 元金额展示：分 → "¥1,234.50"。
export function formatYuan(cents) {
  const value = Number(cents || 0) / 100;
  const fixed = value.toFixed(2);
  const [intPart, decPart] = fixed.split('.');
  const grouped = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  return `¥${grouped}.${decPart}`;
}
