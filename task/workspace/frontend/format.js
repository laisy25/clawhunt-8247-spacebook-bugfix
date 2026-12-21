// 日期时间与金额格式化。
// 业务约定：运营时区为 UTC+08:00（Asia/Shanghai，无夏令时）。
export const BUSINESS_OFFSET_MINUTES = 8 * 60;

const pad = (n) => String(n).padStart(2, '0');

// 把接口返回的 ISO 时间转成页面展示用的 "YYYY-MM-DD HH:MM"。
export function formatLocalMinute(iso) {
  if (!iso) return '';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '';
  return date.toISOString().slice(0, 16).replace('T', ' ');
}

// 把 <input type="datetime-local"> / <input type="date"> 的值转成接口需要的 ISO 时间。
export function localInputToIso(value) {
  if (!value) return '';
  return new Date(value).toISOString();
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
