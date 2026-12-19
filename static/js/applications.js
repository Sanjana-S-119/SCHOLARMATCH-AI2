/* Application tracking records, status updates, notes and timelines. */
(function () {
  'use strict';
  if (!window.SM) return;

  function statuses() {
    return ['Interested', 'Preparing Documents', 'Ready to Apply', 'Applied', 'Under Review', 'Approved', 'Rejected'];
  }

  function render(items) {
    var container = document.getElementById('appList');
    if (!items.length) {
      container.innerHTML = '<div class="empty-state py-5 text-center"><i class="bi bi-clipboard"></i>' +
        '<h5 class="mt-3">No tracked applications</h5><p class="text-muted">Open a scholarship and choose “Track application” to start.</p>' +
        '<a class="btn btn-sm btn-primary" href="/scholarships">Browse scholarships</a></div>';
      return;
    }
    container.innerHTML = items.map(function (app) {
      var s = app.scholarship || {};
      var options = statuses().map(function (status) {
        return '<option value="' + status + '" ' + (status === app.application_status ? 'selected' : '') + '>' + status + '</option>';
      }).join('');
      var history = (app.status_history || []).slice().reverse().map(function (h) {
        return '<li><strong>' + SM.escapeHtml(h.status) + '</strong> <span class="text-muted">' + SM.formatDate(h.changed_at) + '</span></li>';
      }).join('');
      return '<div class="card mb-3"><div class="card-body"><div class="row g-3">' +
        '<div class="col-lg-5"><div class="d-flex justify-content-between"><h5 class="card-title">' +
        (s.id ? '<a href="/scholarships/' + SM.escapeHtml(s.id) + '">' + SM.escapeHtml(s.scholarship_name) + '</a>' : SM.escapeHtml(s.scholarship_name || 'Scholarship unavailable')) + '</div></h5>' +
        '<span class="badge bg-primary-subtle text-primary">Internal tracking</span></div>' +
        '<div class="meta-line">' + SM.escapeHtml(s.provider_name || '') + '</div>' +
        '<div class="small mt-2"><strong>Reference:</strong> ' + SM.escapeHtml(app.application_reference) + '<br>' +
        '<strong>Started:</strong> ' + SM.formatDate(app.application_date) + '<br>' +
        '<strong>External deadline:</strong> ' + SM.formatDate(s.application_deadline) + '</div>' +
        (s.official_application_url ? '<a class="btn btn-sm btn-outline-primary mt-2" target="_blank" rel="noopener" href="' + SM.escapeHtml(s.official_application_url) + '">Apply on official site</a>' : '') +
        '</div><div class="col-lg-4"><label class="form-label small">Status</label>' +
        '<select class="form-select form-select-sm mb-2" data-id="' + SM.escapeHtml(app._id) + '">' + options + '</select>' +
        '<label class="form-label small">Notes</label><textarea class="form-control form-control-sm" rows="2" data-note="' + SM.escapeHtml(app._id) + '">' + SM.escapeHtml(app.notes || '') + '</textarea>' +
        '<button class="btn btn-sm btn-primary mt-2" data-save="' + SM.escapeHtml(app._id) + '">Save update</button></div>' +
        '<div class="col-lg-3"><h6 class="small">Timeline</h6><ul class="timeline">' + history + '</ul>' +
        '<button class="btn btn-sm btn-outline-danger mt-2" data-delete="' + SM.escapeHtml(app._id) + '">Delete record</button></div>' +
        '</div><p class="small text-muted mt-3 mb-0"><i class="bi bi-info-circle me-1"></i>This record is private tracking. It does not submit an application to any external portal.</p></div></div>';
    }).join('');
  }

  document.addEventListener('DOMContentLoaded', async function () {
    if (!document.getElementById('appList')) return;
    async function load() {
      var status = document.getElementById('statusFilter').value;
      SM.hide('appList'); SM.show('appLoading');
      try {
        var response = await SM.api('/api/applications' + (status ? '?status=' + encodeURIComponent(status) : ''));
        document.getElementById('appCount').textContent = response.data.total + ' records';
        render(response.data.items || []);
        SM.hide('appLoading'); SM.show('appList');
        bind();
      } catch (error) { SM.hide('appLoading'); SM.alert('appAlert', SM.errorText(error), 'danger'); }
    }
    function bind() {
      document.querySelectorAll('[data-save]').forEach(function (button) {
        button.addEventListener('click', async function () {
          var id = button.dataset.save;
          SM.setBusy(button, true);
          try {
            await SM.api('/api/applications/' + id, {
              method: 'PUT',
              body: {
                application_status: document.querySelector('select[data-id="' + id + '"]').value,
                notes: document.querySelector('textarea[data-note="' + id + '"]').value
              }
            });
            SM.toast('Application updated', 'success'); await load();
          } catch (error) { SM.toast(SM.errorText(error), 'error'); SM.setBusy(button, false, 'Save update'); }
        });
      });
      document.querySelectorAll('[data-delete]').forEach(function (button) {
        button.addEventListener('click', async function () {
          if (!await SM.confirm('Delete this tracking record? This cannot be undone.')) return;
          try {
            await SM.api('/api/applications/' + button.dataset.delete, { method: 'DELETE' });
            SM.toast('Tracking record deleted', 'success'); await load();
          } catch (error) { SM.toast(SM.errorText(error), 'error'); }
        });
      });
    }
    document.getElementById('statusFilter').addEventListener('change', load);
    load();
  });
})();
