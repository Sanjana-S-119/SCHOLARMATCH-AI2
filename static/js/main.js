/* Shared API client, validation feedback and UI helpers. */
(function () {
  'use strict';
  var SM = {};
  var tokenMeta = document.querySelector('meta[name="csrf-token"]');

  SM.getToken = function () { return tokenMeta ? tokenMeta.getAttribute('content') : ''; };
  SM.setToken = function (value) { if (tokenMeta) tokenMeta.setAttribute('content', value); };

  SM.api = async function (url, options) {
    options = options || {};
    var method = options.method || 'GET';
    var headers = { 'Accept': 'application/json' };
    if (method !== 'GET' && method !== 'HEAD') headers['X-CSRF-Token'] = SM.getToken();
    if (typeof options.body !== 'undefined') headers['Content-Type'] = 'application/json';
    var response;
    try {
      response = await fetch(url, {
        method: method,
        headers: headers,
        credentials: 'same-origin',
        body: typeof options.body !== 'undefined' ? JSON.stringify(options.body) : undefined
      });
    } catch (error) {
      throw { status: 0, message: 'Network error. Check your connection and try again.', errors: [] };
    }
    var payload = {};
    try { payload = await response.json(); } catch (error) { payload = {}; }
    if (!response.ok) {
      var protectedPage = ['/dashboard', '/profile', '/education', '/scholarships', '/recommendations',
        '/saved-scholarships', '/applications', '/admin'].some(function (path) {
        return window.location.pathname.indexOf(path) === 0;
      });
      if (response.status === 401 && protectedPage && url.indexOf('/api/auth/') === -1) {
        window.location.href = '/login';
      }
      var err = new Error(payload.message || 'Request failed (' + response.status + ')');
      err.status = response.status;
      err.errors = payload.errors || [];
      err.payload = payload;
      throw err;
    }
    return payload;
  };

  SM.refreshCsrf = async function () {
    try {
      var response = await SM.api('/api/csrf-token');
      SM.setToken(response.data.csrf_token);
    } catch (error) { /* token from the page remains valid */ }
  };

  SM.toast = function (message, type) {
    var root = document.getElementById('toast-root');
    if (!root) return;
    var el = document.createElement('div');
    el.className = 'toast-sm ' + (type || 'info');
    el.textContent = message;
    root.appendChild(el);
    setTimeout(function () { el.remove(); }, 5000);
  };

  SM.alert = function (containerId, message, type) {
    var container = document.getElementById(containerId);
    if (!container) return;
    container.innerHTML = '<div class="alert alert-' + (type || 'info') + ' py-2 mb-3">' + SM.escapeHtml(message) + '</div>';
  };

  SM.clearAlert = function (containerId) {
    var container = document.getElementById(containerId);
    if (container) container.innerHTML = '';
  };

  SM.escapeHtml = function (value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, function (char) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char];
    });
  };

  SM.formatDate = function (value) {
    if (!value) return '—';
    var date = new Date(value);
    if (isNaN(date.getTime())) return SM.escapeHtml(value);
    return date.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
  };

  SM.show = function (id) { var el = document.getElementById(id); if (el) el.style.display = ''; };
  SM.hide = function (id) { var el = document.getElementById(id); if (el) el.style.display = 'none'; };

  SM.setBusy = function (button, busy, label) {
    if (!button) return;
    button.disabled = busy;
    var span = button.querySelector('.btn-label');
    if (span) span.textContent = busy ? 'Working…' : (label || span.textContent);
    if (busy && !span) button.textContent = 'Working…';
  };

  SM.errorText = function (error) {
    if (error && error.errors && error.errors.length) return error.errors.join(' ');
    return error && error.message ? error.message : 'Something went wrong.';
  };

  SM.applyErrors = function (form, errors) {
    if (!form) return;
    form.querySelectorAll('.is-invalid').forEach(function (el) { el.classList.remove('is-invalid'); });
    form.querySelectorAll('.invalid-feedback').forEach(function (el) { el.textContent = ''; el.classList.remove('d-block'); });
    var list = Array.isArray(errors) ? errors : [errors];
    list.filter(Boolean).forEach(function (message) {
      var text = String(message).toLowerCase();
      var field = ['email', 'password', 'full_name', 'scholarship_name', 'provider_name', 'description',
        'official_source_url', 'confirm_password'].find(function (name) { return text.indexOf(name.replace('_', ' ')) >= 0; });
      if (field && form.elements[field]) {
        form.elements[field].classList.add('is-invalid');
        var feedback = form.querySelector('[data-for="' + field + '"]');
        if (feedback) { feedback.textContent = message; feedback.classList.add('d-block'); }
      }
    });
  };

  SM.confirm = function (message) {
    return new Promise(function (resolve) {
      var wrapper = document.createElement('div');
      wrapper.className = 'modal fade';
      wrapper.innerHTML = '<div class="modal-dialog modal-dialog-centered"><div class="modal-content">' +
        '<div class="modal-header"><h5 class="modal-title">Please confirm</h5><button type="button" class="btn-close" data-bs-dismiss="modal"></button></div>' +
        '<div class="modal-body"><p class="mb-0">' + SM.escapeHtml(message) + '</p></div>' +
        '<div class="modal-footer"><button type="button" class="btn btn-outline-secondary" data-action="cancel">Cancel</button>' +
        '<button type="button" class="btn btn-danger" data-action="confirm">Confirm</button></div></div></div>';
      document.body.appendChild(wrapper);
      var modal = new bootstrap.Modal(wrapper);
      wrapper.addEventListener('hidden.bs.modal', function () { wrapper.remove(); });
      wrapper.querySelector('[data-action="cancel"]').addEventListener('click', function () { modal.hide(); resolve(false); });
      wrapper.querySelector('[data-action="confirm"]').addEventListener('click', function () { modal.hide(); resolve(true); });
      modal.show();
    });
  };

  SM.formData = function (form) {
    var data = {};
    new FormData(form).forEach(function (value, key) {
      if (Object.prototype.hasOwnProperty.call(data, key)) {
        if (!Array.isArray(data[key])) data[key] = [data[key]];
        data[key].push(value);
      } else {
        data[key] = value;
      }
    });
    return data;
  };

  window.SM = SM;
  document.addEventListener('DOMContentLoaded', function () {
    var logout = document.getElementById('logoutBtn');
    if (logout) {
      logout.addEventListener('click', async function () {
        try { await SM.api('/api/auth/logout', { method: 'POST' }); } catch (error) { /* still navigate */ }
        window.location.href = '/login';
      });
    }
  });
})();
