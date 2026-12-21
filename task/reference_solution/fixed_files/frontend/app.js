import { api } from '/api.js';
import {
  currentBusinessMonth,
  formatLocalMinute,
  formatYuan,
  localInputToIso,
} from '/format.js';

const state = {
  page: 1,
  pageSize: 10,
  date: '',
  status: '',
  month: '',
  spaces: [],
  pages: 1,
  total: 0,
};

const $ = (id) => document.getElementById(id);

function showMessage(el, text, kind) {
  el.textContent = text;
  el.hidden = false;
  el.dataset.kind = kind || 'info';
}

function hideMessage(el) {
  el.hidden = true;
  el.textContent = '';
}

function statusLabel(status) {
  return status === 'cancelled' ? '已取消' : '已确认';
}

function renderSpaces(spaces) {
  const select = $('create-space');
  select.innerHTML = '';
  for (const space of spaces) {
    const option = document.createElement('option');
    option.value = String(space.id);
    option.textContent = `${space.name}（¥${(space.hourly_rate_cents / 100).toFixed(2)}/小时）`;
    select.appendChild(option);
  }
}

function renderBookings(payload) {
  const tbody = $('booking-tbody');
  tbody.innerHTML = '';
  for (const booking of payload.items) {
    const tr = document.createElement('tr');
    tr.dataset.testid = 'booking-row';
    tr.dataset.bookingId = String(booking.id);

    const cells = [
      ['cell-id', `#${booking.id}`],
      ['cell-space', booking.space_name],
      ['cell-customer', booking.customer_name],
      ['cell-start', formatLocalMinute(booking.start_at)],
      ['cell-end', formatLocalMinute(booking.end_at)],
      ['cell-duration', `${booking.duration_minutes} 分钟`],
      ['cell-amount', formatYuan(booking.amount_cents)],
      ['cell-status', statusLabel(booking.status)],
    ];
    for (const [testid, text] of cells) {
      const td = document.createElement('td');
      td.dataset.testid = testid;
      td.textContent = text;
      tr.appendChild(td);
    }

    const actionTd = document.createElement('td');
    if (booking.status === 'confirmed') {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'link-btn';
      btn.dataset.testid = 'cancel-btn';
      btn.dataset.bookingId = String(booking.id);
      btn.textContent = '取消预约';
      btn.addEventListener('click', () => cancelBooking(booking.id));
      actionTd.appendChild(btn);
    } else {
      actionTd.textContent = '—';
    }
    tr.appendChild(actionTd);
    tbody.appendChild(tr);
  }

  $('booking-empty').hidden = payload.items.length > 0;
  state.page = payload.page;
  state.pages = payload.pages;
  state.total = payload.total;
  $('pagination-info').textContent = `第 ${payload.page} / ${payload.pages} 页 · 共 ${payload.total} 条`;
  $('prev-page').disabled = payload.page <= 1;
  $('next-page').disabled = payload.page >= payload.pages;
}

async function loadBookings() {
  try {
    const payload = await api.listBookings({
      date: state.date,
      status: state.status,
      page: state.page,
      page_size: state.pageSize,
    });
    renderBookings(payload);
  } catch (err) {
    showMessage($('action-message'), `加载预约列表失败：${err.message}`, 'error');
  }
}

async function loadReport() {
  const month = $('report-month').value || state.month || currentBusinessMonth();
  state.month = month;
  try {
    const report = await api.monthlyReport(month);
    $('report-total-amount').textContent = formatYuan(report.total_amount_cents);
    $('report-total-minutes').textContent = String(report.total_minutes);
    $('report-total-count').textContent = String(report.booking_count);

    const dayBody = $('report-day-tbody');
    dayBody.innerHTML = '';
    for (const day of report.by_day) {
      const tr = document.createElement('tr');
      tr.dataset.testid = 'report-day-row';
      for (const text of [day.date, String(day.booking_count), String(day.minutes), formatYuan(day.amount_cents)]) {
        const td = document.createElement('td');
        td.textContent = text;
        tr.appendChild(td);
      }
      dayBody.appendChild(tr);
    }

    const spaceBody = $('report-space-tbody');
    spaceBody.innerHTML = '';
    for (const space of report.by_space) {
      const tr = document.createElement('tr');
      tr.dataset.testid = 'report-space-row';
      for (const text of [space.space_name, String(space.booking_count), String(space.minutes), formatYuan(space.amount_cents)]) {
        const td = document.createElement('td');
        td.textContent = text;
        tr.appendChild(td);
      }
      spaceBody.appendChild(tr);
    }
    hideMessage($('report-message'));
  } catch (err) {
    showMessage($('report-message'), `加载结算失败：${err.message}`, 'error');
  }
}

async function cancelBooking(bookingId) {
  try {
    await api.cancelBooking(bookingId);
    showMessage($('action-message'), `预约 #${bookingId} 已取消`, 'success');
    await loadBookings();
    await loadReport();
  } catch (err) {
    showMessage($('action-message'), `取消失败：${err.message}`, 'error');
  }
}

async function submitCreate(event) {
  event.preventDefault();
  hideMessage($('create-message'));
  const payload = {
    space_id: Number($('create-space').value),
    customer_name: $('create-customer').value,
    start_at: localInputToIso($('create-start').value),
    end_at: localInputToIso($('create-end').value),
  };
  try {
    const booking = await api.createBooking(payload);
    showMessage(
      $('create-message'),
      `预约成功：#${booking.id} ${booking.space_name} ${formatLocalMinute(booking.start_at)} – ${formatLocalMinute(booking.end_at)}`,
      'success',
    );
    $('create-form').reset();
    state.page = 1;
    await loadBookings();
    await loadReport();
  } catch (err) {
    showMessage($('create-message'), `预约失败：${err.message}`, 'error');
  }
}

async function init() {
  $('report-month').value = currentBusinessMonth();
  state.month = $('report-month').value;

  try {
    const data = await api.listSpaces();
    state.spaces = data.items || [];
    renderSpaces(state.spaces);
  } catch (err) {
    showMessage($('action-message'), `加载空间失败：${err.message}`, 'error');
  }

  await loadBookings();
  await loadReport();

  $('search-btn').addEventListener('click', () => {
    // 日期筛选值本身就是运营时区自然日（YYYY-MM-DD），直接传给接口，不做浏览器时区换算。
    state.date = $('date-filter').value;
    state.status = $('status-filter').value;
    state.page = 1;
    loadBookings();
  });

  $('reset-btn').addEventListener('click', () => {
    $('date-filter').value = '';
    $('status-filter').value = '';
    state.date = '';
    state.status = '';
    state.page = 1;
    loadBookings();
  });

  $('prev-page').addEventListener('click', () => {
    if (state.page > 1) {
      state.page -= 1;
      loadBookings();
    }
  });

  $('next-page').addEventListener('click', () => {
    if (state.page < state.pages) {
      state.page += 1;
      loadBookings();
    }
  });

  $('report-load').addEventListener('click', () => loadReport());
  $('create-form').addEventListener('submit', submitCreate);
}

init();
